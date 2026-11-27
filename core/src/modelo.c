#include "interno.h"
const char *ks_version(void) {
    return "0.3.3";
}
int ks_error(ks_circuito *c,const char *fmt,...) {
    va_list a;
    if(!c)return -1;
    va_start(a,fmt);
    vsnprintf(c->error,sizeof(c->error),fmt,a);
    va_end(a);
    return -1;
}
const char *ks_ultimo_error(const ks_circuito *c) {
    return c?c->error:"Circuito nulo";
}
int ks_reservar(void **p,size_t *cap,size_t necesidad,size_t ancho) {
    size_t n=*cap?*cap:16;
    void *nuevo;
    if(necesidad<=*cap)return 0;
    if(!ancho||necesidad>SIZE_MAX/ancho)return -1;
    while(n<necesidad) {
        if(n>SIZE_MAX/2) {
            n=necesidad;
            break;
        }
        n*=2;
    }
    if(n>SIZE_MAX/ancho)n=necesidad;
    nuevo=realloc(*p,n*ancho);
    if(!nuevo)return -1;
    memset((char*)nuevo+(*cap)*ancho,0,(n-*cap)*ancho);
    *p=nuevo;
    *cap=n;
    return 0;
}
void ks_liberar_modelo(ModeloExterno *m) {
    if(!m)return;
    free(m->propiedad);
    free(m->E);
    free(m->evaluacion);
    free(m->nodos);
    free(m->mapa);
    free((void*)m->contrato.dominios);
    free((void*)m->contrato.diferenciales);
    free((void*)m->contrato.iniciales);
    free(m);
}
ks_circuito *ks_crear(void) {
    ks_circuito *c=calloc(1,sizeof(*c));
    if(c) {
        c->newton_limites[0]=100;c->newton_limites[1]=30;c->newton_limites[2]=100;c->newton_limites[3]=150;
        c->max_iter_modos=256;
        c->max_busqueda_modos=4096;
        c->resultado.dueno=c;
    }
    return c;
}
void ks_destruir(ks_circuito *c) {
    int i;
    if(!c)return;
    ks_liberar_espacios(c);
    for(i=0;i<c->ncache;i++) {
        ks_lu_densa.liberar(&c->cache[i].sistema);ks_rango_liberar(&c->cache[i].rango);
        free(c->cache[i].modos);
    }
    for(i=0;i<c->nc;i++) {
        ks_liberar_modelo(c->comp[i].externo);
        free(c->comp[i].memoria);
        free(c->comp[i].a);
        free(c->comp[i].b);
    }
    free(c->nodos);
    free(c->comp);
    free(c->acop);
    free(c->dinamica);
    free(c->ic);
    free(c->orden_senales);
    free(c->seleccion);
    free(c->cache);
    free(c->z);
    free(c->cola);
    free(c->reg);
    ks_limpiar_resultado(&c->resultado);
    free(c);
}
int ks_limites_modos(ks_circuito *c,int iteraciones,int busqueda) {
    if(!c)return -1;
    if(iteraciones<1||busqueda<0)return ks_error(c,"Presupuesto de modos inválido");
    c->max_iter_modos=iteraciones;
    c->max_busqueda_modos=busqueda;
    return 0;
}
void ks_configurar(ks_config *p,int tipo) {
    int i;
    if(!p)return;
    memset(p,0,sizeof(*p));
    p->tamano=sizeof(*p);
    p->tipo=tipo;
    for(i=0;i<4;i++)p->nodos[i]=-1;
    for(i=0;i<8;i++)p->entradas[i]=-1;
    if(tipo==KS_SATURACION) {
        p->p[0]=-1;
        p->p[1]=1;
    }
    if(tipo==KS_PI) {
        p->p[3]=-1;
        p->p[4]=1;
    }
    if(tipo==KS_SHOCKLEY) {
        p->p[0]=1e-12;
        p->p[1]=1;
        p->p[2]=0.02585;
    }
    if(tipo==KS_SUMA)for(i=0;i<8;i++)p->p[i]=1;
}
void ks_opciones_defecto(ks_opciones *p) {
    if(!p)return;
    memset(p,0,sizeof(*p));
    p->tamano=sizeof(*p);
    p->adaptativo=1;
    p->rtol=1e-5;
    p->atol_potencial=1e-7;
    p->atol_flujo=1e-9;
    p->atol_estado=1e-8;
    p->paso_max=1e-4;
    p->paso_min=1e-13;
    p->tiempo_final=0.01;
    p->tolerancia_evento=1e-11;
    p->cache_max=16;
    p->pasos_max=2000000;
}
int ks_buscar_nodo(const ks_circuito *c,const char *s) {
    int i;
    if(!c||!s)return ks_error((ks_circuito*)c,"Búsqueda con puntero nulo");
    for(i=0;i<c->nn;i++)if(!strcmp(c->nodos[i].nombre,s))return i;
    return ks_error((ks_circuito*)c,"No existe nodo: %s",s);
}
int ks_buscar_componente(const ks_circuito *c,const char *s) {
    int i;
    if(!c||!s)return ks_error((ks_circuito*)c,"Búsqueda con puntero nulo");
    for(i=0;i<c->nc;i++)if(!strcmp(c->comp[i].nombre,s))return i;
    return ks_error((ks_circuito*)c,"No existe componente: %s",s);
}
int ks_nodo(ks_circuito *c,const char *s,int dominio,int ref) {
    if(!c)return -1;
    Nodo *n;
    if(c->compilado)return ks_error(c,"El modelo ya está compilado");
    if(!s||!*s||strlen(s)>=KS_NOMBRE-12)return ks_error(c,"Nombre de nodo inválido o límite de nodos excedido");
    if(ks_buscar_nodo(c,s)>=0)return ks_error(c,"Nodo duplicado: %s",s);
    if(dominio<0||dominio>1)return ks_error(c,"Dominio térmico reservado o dominio desconocido: %s",s);
    if(c->nn==INT_MAX||ks_reservar((void**)&c->nodos,&c->cap_nodos,(size_t)c->nn+1,sizeof(Nodo)))return ks_error(c,"Sin memoria de nodos");
    n=&c->nodos[c->nn];
    strcpy(n->nombre,s);
    n->dominio=dominio;
    n->ref=!!ref;
    return c->nn++;
}
int ks_agregar_dinamico(ks_circuito *c,const char *s,const ks_config *p,const double *a,int na,const double *b,int nb) {
    Componente *m;
    double *aa=NULL,*bb=NULL;
    int i;
    if(!c)return -1;
    if(c->compilado)return ks_error(c,"El modelo ya está compilado");
    if(!s||!*s||strlen(s)>=KS_NOMBRE-16||!p||p->tamano!=sizeof(*p)||na<0||nb<0||(na&&!a)||(nb&&!b))return ks_error(c,"Configuración o vectores inválidos");
    if(ks_buscar_componente(c,s)>=0)return ks_error(c,"Componente duplicado: %s",s);
    if(p->tipo<0||p->tipo>KS_PLL)return ks_error(c,"Tipo desconocido: %s",s);
    for(i=0;i<16;i++)if(!isfinite(p->p[i]))return ks_error(c,"Parámetro no finito: %s",s);
    for(i=0;i<na;i++)if(!isfinite(a[i]))return ks_error(c,"Coeficiente a no finito: %s",s);
    for(i=0;i<nb;i++)if(!isfinite(b[i]))return ks_error(c,"Coeficiente b no finito: %s",s);
    if(!isfinite(p->periodo)||!isfinite(p->origen))return ks_error(c,"Periodo/origen no finito: %s",s);
    if(na) {
        aa=malloc((size_t)na*sizeof(double));
        if(!aa)return ks_error(c,"Sin memoria");
        memcpy(aa,a,(size_t)na*sizeof(double));
    }
    if(nb) {
        bb=malloc((size_t)nb*sizeof(double));
        if(!bb) {
            free(aa);
            return ks_error(c,"Sin memoria");
        }
        memcpy(bb,b,(size_t)nb*sizeof(double));
    }
    if(c->nc==INT_MAX||ks_reservar((void**)&c->comp,&c->cap_comp,(size_t)c->nc+1,sizeof(Componente))) {
        free(aa);
        free(bb);
        return ks_error(c,"Sin memoria de componentes");
    }
    m=&c->comp[c->nc];
    memset(m,0,sizeof(*m));
    strcpy(m->nombre,s);
    m->cfg=*p;
    m->cfg.na=na;
    m->cfg.nb=nb;
    m->a=aa;
    m->b=bb;
    m->rama=m->rama2=m->estado=m->salida=-1;
    return c->nc++;
}
int ks_agregar(ks_circuito *c,const char *s,const ks_config *p) {
    if(!p||p->tamano!=sizeof(*p)||p->na<0||p->na>16||p->nb<0||p->nb>16)return ks_error(c,"Use ks_agregar_dinamico para vectores externos a ks_config");
    return ks_agregar_dinamico(c,s,p,p->a,p->na,p->b,p->nb);
}
int ks_conectar(ks_circuito *c,int dst,int puerto,int src) {
    if(!c)return -1;
    if(c->compilado||dst<0||dst>=c->nc||src<0||src>=c->nc||puerto<0||puerto>=8)return ks_error(c,"Conexión de señal inválida");
    c->comp[dst].cfg.entradas[puerto]=src;
    return 0;
}
int ks_acoplar(ks_circuito *c,int a,int b,double k) {
    if(!c)return -1;
    int i;
    if(c->compilado||a<0||b<0||a>=c->nc||b>=c->nc||a==b||c->comp[a].cfg.tipo!=KS_L||c->comp[b].cfg.tipo!=KS_L||!isfinite(k)||fabs(k)>=1)return ks_error(c,"Acoplamiento inválido: se exige L>0 y |k|<1 (§II.3.1)");
    for(i=0;i<c->nac;i++)if((c->acop[i].a==a&&c->acop[i].b==b)||(c->acop[i].a==b&&c->acop[i].b==a))return ks_error(c,"Acoplamiento duplicado");
    if(c->nac==INT_MAX||ks_reservar((void**)&c->acop,&c->cap_acop,(size_t)c->nac+1,sizeof(Acoplamiento)))return ks_error(c,"Sin memoria de acoplamientos");
    c->acop[c->nac].a=a;
    c->acop[c->nac].b=b;
    c->acop[c->nac++].k=k;
    return 0;
}
static int fisico(int t) {
    return t<=KS_SENSOR_ANGULO||t==KS_CANAL_IGBT;
}
static int puertos(int t) {
    return t==KS_TRANSFORMADOR?4:(fisico(t)?2:0);
}
static int raiz(int *p,int a) {
    while(p[a]!=a)a=p[a];
    return a;
}
static int error_topologia(ks_circuito *c,int nodo,int componente) {
    size_t len;
    int i,j;
    if(nodo>=0)ks_error(c,"Isla sin referencia: nodo %s (§I.6). Componentes:",c->nodos[nodo].nombre);
    else ks_error(c,"Lazo de fuentes de tensión/capacitores en %s (§I.6). Ramas C/V a revisar:",c->comp[componente].nombre);
    len=strlen(c->error);
    for(i=0;i<c->nc;i++) {
        int incluir=0,t=c->comp[i].cfg.tipo;
        if(nodo<0)incluir=t==KS_C||t==KS_V||t==KS_AMPERIMETRO;
        else for(j=0;j<puertos(t);j++)if(c->comp[i].cfg.nodos[j]==nodo)incluir=1;
        if(incluir&&len+KS_NOMBRE+2<sizeof(c->error))len+=(size_t)snprintf(c->error+len,sizeof(c->error)-len," %s",c->comp[i].nombre);
    }
    return -1;
}
static void unir(int *p,int a,int b) {
    p[raiz(p,a)]=raiz(p,b);
}
static int visita(ks_circuito *c,int id,int *marca) {
    int j,t=c->comp[id].cfg.tipo;
    if(marca[id]==2)return 0;
    if(marca[id]==1)return ks_error(c,"Lazo algebraico de señales en %s (§IV.2)",c->comp[id].nombre);
    marca[id]=1;
    /* Salidas sin paso directo rompen el grafo; las entradas sí se validan. */ if(t!=KS_INTEGRADOR&&t!=KS_PI&&t!=KS_PLL&&t!=KS_ZOH&&t!=KS_RETARDO&&t!=KS_PWM&&t!=KS_TIEMPO_MUERTO&&t!=KS_INTEGRADOR_DISCRETO&&t!=KS_TRANSFERENCIA_DISCRETA&&!(t==KS_TRANSFERENCIA&&(c->comp[id].cfg.nb<c->comp[id].cfg.na||c->comp[id].b[0]==0))) {
        for(j=0;j<8;j++) {
            int src=c->comp[id].cfg.entradas[j];
            if(src>=0&&visita(c,src,marca))return -1;
        }
    }
    marca[id]=2;
    c->orden_senales[c->norden++]=id;
    return 0;
}
static int nuevo(ks_circuito *c,int dinamica,double ic) {
    int k=c->n;
    size_t nueva;
    double *x;
    int *d;
    if(c->fallo_memoria||k==INT_MAX) {
        c->fallo_memoria=1;
        return -1;
    }
    if((size_t)k>=c->cap_variables) {
        nueva=c->cap_variables?2*c->cap_variables:32;
        if(nueva>SIZE_MAX/sizeof(double)) {
            c->fallo_memoria=1;
            return -1;
        }
        x=calloc(nueva,sizeof(double));
        d=calloc(nueva,sizeof(int));
        if(!x||!d) {
            free(x);
            free(d);
            c->fallo_memoria=1;
            return -1;
        }
        if(c->cap_variables) {
            memcpy(x,c->ic,c->cap_variables*sizeof(double));
            memcpy(d,c->dinamica,c->cap_variables*sizeof(int));
        }
        free(c->ic);
        free(c->dinamica);
        c->ic=x;
        c->dinamica=d;
        c->cap_variables=nueva;
    }
    c->n++;
    c->dinamica[k]=dinamica;
    c->ic[k]=ic;
    if(dinamica)c->nd++;
    return k;
}
static int compilar_interno(ks_circuito *c,int *pa,int *pc,int *marca,int *li) {
    int i,j,k;
    double *mat=NULL;
    int nl=0;
    if(c->compilado)return 0;
    if(!c->nn||!c->nc)return ks_error(c,"Circuito vacío");
    c->n=c->nd=c->norden=0;
    c->fallo_memoria=0;
    for(i=0;i<c->nn;i++) {
        pa[i]=pc[i]=i;
        c->nodos[i].z=c->nodos[i].ref?-1:nuevo(c,0,0);
    }
    for(i=0;i<c->nc;i++) {
        Componente *m=&c->comp[i];
        ks_config *p=&m->cfg;
        int t=p->tipo,np=puertos(t),dom=(t==KS_INERCIA||t==KS_FRICCION||t==KS_PAR||t==KS_VELOCIDAD||t==KS_EJE||t==KS_SENSOR_VELOCIDAD||t==KS_SENSOR_ANGULO)?KS_ROTACIONAL:KS_ELECTRICO;
        if(t==KS_EXTERNO) {
            ModeloExterno *ext=m->externo;
            if(!ext)return ks_error(c,"Falta contrato externo en %s",m->nombre);
            m->estado=c->n;
            m->orden=ext->contrato.internas;
            for(j=0;j<ext->contrato.puertos;j++) {
                int l;
                if(ext->nodos[j]<0||ext->nodos[j]>=c->nn||c->nodos[ext->nodos[j]].dominio!=ext->contrato.dominios[j])return ks_error(c,"Puerto/dominio externo incompatible: %s",m->nombre);
                int id=ext->nodos[j];
                if(id<0||id>=c->nn||c->nodos[id].dominio!=ext->contrato.dominios[j])return ks_error(c,"Dominio externo incompatible en %s",m->nombre);
                ext->mapa[j]=c->nodos[id].z;
                for(l=0;l<j;l++)if(ext->contrato.dominios[l]==ext->contrato.dominios[j])unir(pa,id,ext->nodos[l]);
            }
            m->estado=c->n;
            m->orden=ext->contrato.internas;
            for(j=0;j<ext->contrato.internas;j++)ext->mapa[ext->contrato.puertos+j]=nuevo(c,ext->contrato.diferenciales[j],ext->contrato.iniciales[j]);
            if(c->fallo_memoria)return ks_error(c,"Sin memoria de incógnitas");
            continue;
        }
        for(j=0;j<np;j++)if(p->nodos[j]<0||p->nodos[j]>=c->nn||c->nodos[p->nodos[j]].dominio!=dom)return ks_error(c,"Puertos o dominios incompatibles en %s",m->nombre);
        if(np) {
            int a=p->nodos[0],b=p->nodos[1];
            if(a==b)return ks_error(c,"Terminales idénticos en %s",m->nombre);
            if(t!=KS_I&&t!=KS_PAR&&t!=KS_VOLTIMETRO&&t!=KS_SENSOR_VELOCIDAD&&t!=KS_SENSOR_ANGULO)unir(pa,a,b);
            if(np==4)unir(pa,p->nodos[2],p->nodos[3]);
            if(t==KS_C||t==KS_V||t==KS_AMPERIMETRO) {
                if(raiz(pc,a)==raiz(pc,b))return error_topologia(c,-1,i);
                unir(pc,a,b);
            }
        }
        if((t==KS_R||t==KS_C||t==KS_L||t==KS_INERCIA)&&p->p[0]<=0)return ks_error(c,"%s exige valor positivo",m->nombre);
        if(t==KS_FRICCION&&p->p[0]<0)return ks_error(c,"Fricción negativa en %s",m->nombre);
        if(t==KS_EJE&&(p->p[0]<0||p->p[1]<0))return ks_error(c,"Rigidez/amortiguamiento negativos en %s",m->nombre);
        if(t==KS_TRANSFORMADOR&&p->p[0]==0)return ks_error(c,"Relación n nula en %s",m->nombre);
        if((t==KS_INTERRUPTOR||t==KS_DIODO||t==KS_SCR||t==KS_CANAL_IGBT)&&(p->p[0]<0||p->p[1]<0||p->p[2]<0))return ks_error(c,"Ron, Goff y Vf deben ser no negativos en %s",m->nombre);
        if(t==KS_SHOCKLEY&&(p->p[0]<=0||p->p[1]<=0||p->p[2]<=0||p->p[3]<0))return ks_error(c,"Is,n,VT>0 y Rs>=0 requeridos en %s",m->nombre);
        if((t==KS_SATURACION&&p->p[0]>p->p[1])||(t==KS_PI&&(p->p[3]>p->p[4]||p->p[2]<0)))return ks_error(c,"Límites/anti-windup inválidos en %s",m->nombre);
        if(((t>=KS_PI&&t<=KS_PWM)||t==KS_PLL)&&(!isfinite(p->periodo)||p->periodo<=0||!isfinite(p->origen)||p->origen<0))return ks_error(c,"Periodo Ts/Tsw inválido en %s",m->nombre);
        if(t==KS_TIEMPO_MUERTO&&p->p[0]<0)return ks_error(c,"Tiempo muerto negativo en %s",m->nombre);
        if(t==KS_RETARDO&&(p->p[0]<1||p->p[0]>INT_MAX||p->p[0]!=floor(p->p[0])))return ks_error(c,"Retardo exige un número entero positivo de muestras en %s",m->nombre);
        if(t==KS_INTEGRADOR_DISCRETO&&(p->p[1]<0||p->p[1]>2||p->p[1]!=floor(p->p[1])))return ks_error(c,"Método discreto inválido en %s",m->nombre);
        if(t==KS_V||t==KS_I||t==KS_PAR||t==KS_VELOCIDAD||t==KS_CONSTANTE) {
            if(p->onda<0||p->onda>KS_PWL)return ks_error(c,"Onda inválida en %s",m->nombre);
            if((p->onda==KS_SENO_PICO||p->onda==KS_SENO_RMS)&&p->p[1]<0)return ks_error(c,"Frecuencia negativa en %s",m->nombre);
            if(p->onda==KS_ESCALON&&p->p[2]<0)return ks_error(c,"Tiempo de escalón negativo en %s",m->nombre);
            if(p->onda==KS_PWL) {
                if(p->na<2||p->nb!=p->na)return ks_error(c,"PWL requiere pares de tiempo/valor en %s",m->nombre);
                for(j=0;j<p->na;j++)if(m->a[j]<0||(j&&m->a[j]<=m->a[j-1]))return ks_error(c,"Tiempos PWL no crecientes en %s",m->nombre);
            }
        }
        if(t==KS_TRANSFERENCIA||t==KS_TRANSFERENCIA_DISCRETA) {
            if(p->na<1||p->nb<1||(t==KS_TRANSFERENCIA&&p->nb>p->na)||m->a[0]==0)return ks_error(c,"Coeficientes de transferencia inválidos en %s",m->nombre);
            m->orden=p->na-1;
        }
        if(t>=KS_CLARKE&&t<=KS_MODULADOR_TRIFASICO&&(p->p[0]<0||p->p[0]>2||p->p[0]!=floor(p->p[0])))return ks_error(c,"Índice de terna inválido en %s",m->nombre);
        if(t==KS_MODULADOR_TRIFASICO&&p->entradas[3]<0&&p->p[1]<=0)return ks_error(c,"Vdc positivo requerido en %s",m->nombre);
        if(t==KS_SENSOR_MAQUINA||t==KS_HALL) {
            int destino,canal;
            if(p->p[1]<0||p->p[1]>=c->nc||p->p[1]!=floor(p->p[1])||p->p[0]<0||p->p[0]>14||p->p[0]!=floor(p->p[0]))return ks_error(c,"Índices de sensor inválidos");
            destino=(int)p->p[1];
            canal=(int)p->p[0];
            if(p->p[1]!=destino||destino<0||destino>=c->nc||p->p[0]!=canal||canal<0||canal>(t==KS_HALL?14:11)||!c->comp[destino].externo||c->comp[destino].externo->base_sensores<0||(t==KS_HALL&&(canal<12||c->comp[destino].externo->tipo_maquina!=KS_BLDC)))return ks_error(c,"Sensor de máquina incompatible: %s",m->nombre);
        }
        if(t==KS_PLL&&(p->p[1]<0||p->p[2]<0||p->p[3]<=0||p->p[4]>p->p[5]||p->p[0]<p->p[4]||p->p[0]>p->p[5]||p->p[7]<0||p->p[7]>1||p->p[7]!=floor(p->p[7])))return ks_error(c,"PLL: ganancias, umbral, límites o salida inválidos");
        if(t==KS_L) {
            m->rama=nuevo(c,1,p->p[1]);
            li[nl++]=i;
        }
        else if(t==KS_C||t==KS_INERCIA) {
            m->rama=nuevo(c,0,0);
            m->estado=nuevo(c,1,p->p[1]);
        }
        else if(t==KS_TRANSFORMADOR) {
            m->rama=nuevo(c,0,0);
            m->rama2=nuevo(c,0,0);
        }
        else if(t==KS_EJE) {
            m->rama=nuevo(c,0,0);
            m->estado=nuevo(c,1,p->p[2]);
        }
        else if(t==KS_V||t==KS_VELOCIDAD||t==KS_AMPERIMETRO||t==KS_INTERRUPTOR||t==KS_DIODO||t==KS_SCR||t==KS_CANAL_IGBT||t==KS_SHOCKLEY) {
            m->rama=nuevo(c,0,0);
            if(t==KS_SHOCKLEY)m->estado=nuevo(c,0,0);
        }
        if(!fisico(t)||t==KS_AMPERIMETRO||t==KS_VOLTIMETRO||t==KS_SENSOR_VELOCIDAD||t==KS_SENSOR_ANGULO) {
            m->salida=nuevo(c,t==KS_INTEGRADOR||t==KS_SENSOR_ANGULO,p->p[0]);
        }
        if(t==KS_TRANSFERENCIA&&m->orden) {
            m->estado=c->n;
            for(j=0;j<m->orden;j++)nuevo(c,1,0);
        }
        if(c->fallo_memoria)return ks_error(c,"Sin memoria de incógnitas");
        m->nmem=(t==KS_RETARDO)?(size_t)p->p[0]:t==KS_TRANSFERENCIA_DISCRETA?(size_t)p->nb+(size_t)p->na:t==KS_PLL?3:1;
        free(m->memoria);
        m->memoria=calloc(m->nmem,sizeof(double));
        if(!m->memoria)return ks_error(c,"Sin memoria de estado discreto");
    }
    if(c->fallo_memoria)return ks_error(c,"Sin memoria de incógnitas");
    for(i=0;i<c->nn;i++)if(!c->nodos[i].ref) {
        int ref=0;
        for(j=0;j<c->nn;j++)if(c->nodos[j].ref&&c->nodos[j].dominio==c->nodos[i].dominio&&raiz(pa,j)==raiz(pa,i))ref=1;
        if(!ref)return error_topologia(c,i,-1);
    }
    /* Una rama inductiva debe pertenecer a un ciclo físico posible, no a un corte L/I. */ for(i=0;i<c->nc;i++)if(c->comp[i].cfg.tipo==KS_L) {
        for(j=0;j<c->nn;j++)pa[j]=j;
        for(j=0;j<c->nc;j++)if(j!=i) {
            ks_config *q=&c->comp[j].cfg;
            int t=q->tipo;
            if(t==KS_EXTERNO) {
                ModeloExterno *ext=c->comp[j].externo;
                for(int a=0;a<ext->contrato.puertos;a++)for(int b=0;b<a;b++)if(ext->contrato.dominios[a]==ext->contrato.dominios[b])unir(pa,ext->nodos[a],ext->nodos[b]);
            }
            if(puertos(t)&&t!=KS_I&&t!=KS_PAR&&t!=KS_VOLTIMETRO&&t!=KS_SENSOR_ANGULO&&t!=KS_SENSOR_VELOCIDAD) {
                unir(pa,q->nodos[0],q->nodos[1]);
                if(t==KS_TRANSFORMADOR)unir(pa,q->nodos[2],q->nodos[3]);
            }
        }
        for(j=0;j<c->nn;j++)for(k=0;k<j;k++)if(c->nodos[j].ref&&c->nodos[k].ref&&c->nodos[j].dominio==c->nodos[k].dominio)unir(pa,j,k);
        if(raiz(pa,c->comp[i].cfg.nodos[0])!=raiz(pa,c->comp[i].cfg.nodos[1]))return ks_error(c,"Inductor abierto o corte L/I: %s (§I.6)",c->comp[i].nombre);
    }
    /* Comprueba SPD de toda la matriz L, además del criterio por pareja (§II.3.1). */ if(nl) {
        mat=(double*)calloc((size_t)nl*nl,sizeof(double));
        if(!mat)return ks_error(c,"Sin memoria");
        for(i=0;i<nl;i++)mat[i*nl+i]=c->comp[li[i]].cfg.p[0];
        for(k=0;k<c->nac;k++) {
            int a=-1,b=-1;
            for(i=0;i<nl;i++) {
                if(li[i]==c->acop[k].a)a=i;
                if(li[i]==c->acop[k].b)b=i;
            }
            mat[a*nl+b]=mat[b*nl+a]=c->acop[k].k*sqrt(mat[a*nl+a]*mat[b*nl+b]);
        }
        for(i=0;i<nl;i++)for(j=0;j<=i;j++) {
            double v=mat[i*nl+j];
            for(k=0;k<j;k++)v-=mat[i*nl+k]*mat[j*nl+k];
            if(i==j) {
                if(v<=1e-14*c->comp[li[i]].cfg.p[0]) {
                    free(mat);
                    return ks_error(c,"Matriz L no definida positiva en %s",c->comp[li[i]].nombre);
                }
                mat[i*nl+j]=sqrt(v);
            }
            else mat[i*nl+j]=v/mat[j*nl+j];
        }
        free(mat);
    }
    for(i=0;i<c->nc;i++)for(j=0;j<8;j++) {
        k=c->comp[i].cfg.entradas[j];
        if(k>=c->nc||(k>=0&&c->comp[k].salida<0))return ks_error(c,"Origen de señal inválido en %s",c->comp[i].nombre);
    }
    for(i=0;i<c->nc;i++)if(visita(c,i,marca))return -1;
    free(c->z);
    c->z=(double*)calloc(MAXIMO((size_t)c->n,1),sizeof(double));
    if(!c->z)return ks_error(c,"Sin memoria");
    c->compilado=1;
    return 0;
}
int ks_compilar(ks_circuito *c) {
    int *scratch,rc;
    if(!c)return -1;
    if(c->compilado)return 0;
    if((size_t)c->nn>SIZE_MAX/(2*sizeof(int))||(size_t)c->nc>SIZE_MAX/(2*sizeof(int))-(size_t)c->nn)return ks_error(c,"Tamaño de circuito no representable");
    scratch=calloc(MAXIMO(2*(size_t)c->nn+2*(size_t)c->nc,1),sizeof(int));
    if(!scratch)return ks_error(c,"Sin memoria topológica");
    free(c->orden_senales);
    c->orden_senales=calloc(MAXIMO((size_t)c->nc,1),sizeof(int));
    if(!c->orden_senales) {
        free(scratch);
        return ks_error(c,"Sin memoria de señales");
    }
    rc=compilar_interno(c,scratch,scratch+c->nn,scratch+2*c->nn,scratch+2*c->nn+c->nc);
    free(scratch);
    return rc;
}
double ks_senal(const ks_circuito *c,int id,const double *z) {
    return id<0?0:z[c->comp[id].salida];
}
int ks_salida(ks_circuito *c,const char *s) {
    if(!c)return -1;
    if(!s||strlen(s)>=KS_NOMBRE)return ks_error(c,"Selección de salida inválida");
    if(c->nseleccion==INT_MAX||ks_reservar((void**)&c->seleccion,&c->cap_seleccion,(size_t)c->nseleccion+1,sizeof(*c->seleccion)))return ks_error(c,"Sin memoria de selección");
    strcpy(c->seleccion[c->nseleccion++],s);
    return 0;
}
static int vector_finito(const double *x) {
    int i;
    if(!x)return 0;
    for(i=0;i<3;i++)if(!isfinite(x[i]))return 0;
    return 1;
}
int ks_clarke(const double x[3],double y[3]) {
    double v[3];
    if(!vector_finito(x)||!y)return -1;
    v[0]=(2*x[0]-x[1]-x[2])/3;
    v[1]=(x[1]-x[2])/sqrt(3.0);
    v[2]=(x[0]+x[1]+x[2])/3;
    if(!vector_finito(v))return -1;
    memcpy(y,v,sizeof(v));
    return 0;
}
int ks_park(const double x[3],double a,double y[3]) {
    double v[3];
    if(!vector_finito(x)||!y||!isfinite(a))return -1;
    v[0]=cos(a)*x[0]+sin(a)*x[1];
    v[1]=-sin(a)*x[0]+cos(a)*x[1];
    v[2]=x[2];
    if(!vector_finito(v))return -1;
    memcpy(y,v,sizeof(v));
    return 0;
}
int ks_inversa_park(const double x[3],double a,double y[3]) {
    int i;
    double v[3];
    if(!vector_finito(x)||!y||!isfinite(a))return -1;
    for(i=0;i<3;i++) {
        double t=a+(i==1?-2:i==2?2:0)*KS_PI_NUM/3;
        v[i]=x[0]*cos(t)-x[1]*sin(t)+x[2];
    }
    if(!vector_finito(v))return -1;
    memcpy(y,v,sizeof(v));
    return 0;
}
int ks_modular_trifasico(const double v[3],double bus,double d[3]) {
    double hi,lo,v0;
    int i;
    if(!vector_finito(v)||!d||!isfinite(bus)||bus<=0)return -1;
    hi=MAXIMO(v[0],MAXIMO(v[1],v[2]));
    lo=MINIMO(v[0],MINIMO(v[1],v[2]));
    v0=-.5*hi-.5*lo;
    if(!isfinite(hi-lo)||hi-lo>bus)return -1;
    for(i=0;i<3;i++)d[i]=.5+(v[i]+v0)/bus;
    return 0;
}
int ks_modular_trifasico_saturado(const double v[3],double bus,double d[3],int *limitado) {
    double hi,lo,span,medio,den;
    int i;
    if(!vector_finito(v)||!d||!limitado||!isfinite(bus)||bus<=0)return -1;
    hi=MAXIMO(v[0],MAXIMO(v[1],v[2]));
    lo=MINIMO(v[0],MINIMO(v[1],v[2]));
    span=hi-lo;
    medio=.5*hi+.5*lo;
    if(!isfinite(span))return -1;
    *limitado=span>bus;
    den=*limitado?span:bus;
    for(i=0;i<3;i++) {
        double valor=.5+(v[i]-medio)/den;
        if(!isfinite(valor))return -1;
        d[i]=MINIMO(1,MAXIMO(0,valor));
    }
    return 0;
}
int ks_agregar_modelo_dinamico(ks_circuito *c,const char *nombre,const int *nodos,const ks_modelo_dinamico *modelo) {
    ks_config cfg;
    ModeloExterno *ext;
    int n,i,j,id;
    if(!c||!modelo||modelo->tamano!=sizeof(*modelo)||modelo->puertos<1||modelo->internas<0||modelo->puertos>INT_MAX-modelo->internas||!nodos||!modelo->dominios||(modelo->internas&&(!modelo->diferenciales||!modelo->iniciales))||!modelo->E||!modelo->K||!modelo->b)return ks_error(c,"Contrato de modelo externo inválido");
    n=modelo->puertos+modelo->internas;
    if((size_t)n>SIZE_MAX/(size_t)n/sizeof(double)/2)return ks_error(c,"Matriz externa no representable");
    for(i=0;i<modelo->internas;i++)if(!isfinite(modelo->iniciales[i]))return ks_error(c,"Estado externo no finito");
    for(i=0;i<n;i++) {
        if(!isfinite(modelo->b[i]))return ks_error(c,"b externo no finito");
        for(j=0;j<n;j++) {
            size_t k=(size_t)i*n+j;
            if(!isfinite(modelo->E[k])||!isfinite(modelo->K[k]))return ks_error(c,"Matriz externa no finita");
            if(modelo->E[k]!=0&&(i<modelo->puertos||!modelo->diferenciales[i-modelo->puertos]||j<modelo->puertos||!modelo->diferenciales[j-modelo->puertos]))return ks_error(c,"E externo debe actuar sólo sobre estados explícitos");
        }
    }
    ext=calloc(1,sizeof(*ext));
    if(!ext)return ks_error(c,"Sin memoria");
    ext->base_sensores=-1;
    ext->contrato=*modelo;
    ext->contrato.dominios=NULL;
    ext->contrato.diferenciales=NULL;
    ext->contrato.iniciales=NULL;
    ext->E=malloc((2*(size_t)n*n+n)*sizeof(double));
    ext->nodos=malloc((size_t)modelo->puertos*sizeof(int));
    ext->mapa=malloc((size_t)n*sizeof(int));
    ext->contrato.dominios=malloc((size_t)modelo->puertos*sizeof(int));
    ext->contrato.diferenciales=malloc(MAXIMO((size_t)modelo->internas,1)*sizeof(int));
    ext->contrato.iniciales=malloc(MAXIMO((size_t)modelo->internas,1)*sizeof(double));
    if(!ext->E||!ext->nodos||!ext->mapa||!ext->contrato.dominios||!ext->contrato.diferenciales||!ext->contrato.iniciales) {
        ks_liberar_modelo(ext);
        return ks_error(c,"Sin memoria de modelo externo");
    }
    ext->K=ext->E+(size_t)n*n;
    ext->b=ext->K+(size_t)n*n;
    memcpy(ext->E,modelo->E,(size_t)n*n*sizeof(double));
    memcpy(ext->K,modelo->K,(size_t)n*n*sizeof(double));
    memcpy(ext->b,modelo->b,(size_t)n*sizeof(double));
    memcpy(ext->nodos,nodos,(size_t)modelo->puertos*sizeof(int));
    memcpy((void*)ext->contrato.dominios,modelo->dominios,(size_t)modelo->puertos*sizeof(int));
    if(modelo->internas) {
        memcpy((void*)ext->contrato.diferenciales,modelo->diferenciales,(size_t)modelo->internas*sizeof(int));
        memcpy((void*)ext->contrato.iniciales,modelo->iniciales,(size_t)modelo->internas*sizeof(double));
    }
    ks_configurar(&cfg,KS_EXTERNO);
    id=ks_agregar(c,nombre,&cfg);
    if(id<0) {
        ks_liberar_modelo(ext);
        return -1;
    }
    c->comp[id].externo=ext;
    return id;
}
int ks_agregar_modelo(ks_circuito *c,const char *nombre,const int *nodos,const ks_modelo *m) {
    ks_modelo_dinamico d;
    if(!m||m->tamano!=sizeof(*m)||m->puertos<1||m->puertos>8||m->internas<0||m->internas>32)return ks_error(c,"Use ks_modelo_dinamico para vectores externos");
    memset(&d,0,sizeof(d));
    d.tamano=sizeof(d);
    d.puertos=m->puertos;
    d.internas=m->internas;
    d.dominios=m->dominios;
    d.diferenciales=m->diferenciales;
    d.iniciales=m->iniciales;
    d.E=m->E;
    d.K=m->K;
    d.b=m->b;
    d.no_lineal=m->no_lineal;
    d.contexto=m->contexto;
    return ks_agregar_modelo_dinamico(c,nombre,nodos,&d);
}
