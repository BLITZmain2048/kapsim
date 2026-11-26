#include "interno.h"
/* §I.10, §IV.1 y §IV.8: heap estable; tiempos periódicos origen+k*T.
 * Las evaluaciones de superficies nunca actualizan memorias ni la cola. */
static int menor(Evento a,Evento b) {
    return a.t<b.t||(a.t==b.t&&a.serie<b.serie);
}
int ks_encolar(ks_circuito *c,Evento e) {
    size_t i,p;
    if(!isfinite(e.t)||e.t<c->t-1e-14)return ks_error(c,"Evento fuera del calendario");
    if(c->ncola==c->capcola) {
        size_t cap=c->capcola?2*c->capcola:64;
        Evento *v=(Evento*)realloc(c->cola,cap*sizeof(Evento));
        if(!v)return ks_error(c,"Sin memoria de eventos");
        c->cola=v;
        c->capcola=cap;
    }
    e.serie=++c->serie;
    i=c->ncola++;
    while(i) {
        p=(i-1)/2;
        if(!menor(e,c->cola[p]))break;
        c->cola[i]=c->cola[p];
        i=p;
    }
    c->cola[i]=e;
    return 0;
}
Evento ks_extraer(ks_circuito *c) {
    Evento e=c->cola[0],v=c->cola[--c->ncola];
    size_t i=0,j;
    while((j=2*i+1)<c->ncola) {
        if(j+1<c->ncola&&menor(c->cola[j+1],c->cola[j]))j++;
        if(!menor(c->cola[j],v))break;
        c->cola[i]=c->cola[j];
        i=j;
    }
    if(c->ncola)c->cola[i]=v;
    return e;
}
int ks_anotar(ks_circuito *c,int id,int antes,int despues,int tipo) {
    Registro *r;
    if(c->nreg==c->capreg) {
        size_t cap=c->capreg?2*c->capreg:128;
        Registro *v=(Registro*)realloc(c->reg,cap*sizeof(Registro));
        if(!v)return ks_error(c,"Sin memoria de bitácora");
        c->reg=v;
        c->capreg=cap;
    }
    r=&c->reg[c->nreg++];
    r->t=c->t;
    r->id=id;
    r->antes=antes;
    r->despues=despues;
    r->tipo=tipo;
    r->paso=r->error=0;
    c->estad.eventos++;
    return 0;
}
static double potencial(ks_circuito *c,int id,const double *z) {
    int j=c->nodos[id].z;
    return j<0?0:z[j];
}
static int habilitado(ks_circuito *c,Componente *m,const double *z) {
    return ks_senal(c,m->cfg.entradas[0],z)>.5;
}
double ks_superficie(ks_circuito *c,int id,const double *z) {
    Componente *m=&c->comp[id];
    ks_config *q=&m->cfg;
    double u=ks_senal(c,q->entradas[0],z),v;
    switch(q->tipo) {
        case KS_EXTERNO:
        if(m->externo&&m->externo->eventos_angulares) {
            double ang=z[m->estado+m->externo->base_sensores+2];
            double centro=KS_PI_NUM/6+(m->modo+.5)*KS_PI_NUM/3;
            double delta=remainder(ang-centro,2*KS_PI_NUM);
            return KS_PI_NUM/6-fabs(delta);
        }
        return 1;
        case KS_HALL:
        {
            Componente *origen=&c->comp[(int)q->p[1]];
            double ang=z[origen->estado+origen->externo->base_sensores+2];
            v=sin(ang+((int)q->p[0]==13?-2:(int)q->p[0]==14?2:0)*KS_PI_NUM/3);
            return m->modo?v:-v;
        }
        case KS_INTERRUPTOR:
        return m->modo?u-.5:.5-u;
        case KS_DIODO:
        case KS_SCR:
        case KS_CANAL_IGBT:
        if(!m->modo&&(q->tipo==KS_SCR||q->tipo==KS_CANAL_IGBT)&&!habilitado(c,m,z))return .5-u;
        if(m->modo)return q->tipo==KS_CANAL_IGBT?MINIMO(z[m->rama]-q->p[1]*q->p[2],u-.5):z[m->rama]-q->p[1]*q->p[2];
        v=potencial(c,q->nodos[0],z)-potencial(c,q->nodos[1],z);
        return q->p[2]-v;
        case KS_SATURACION:
        return m->modo<0?q->p[0]-u:m->modo>0?u-q->p[1]:MINIMO(u-q->p[0],q->p[1]-u);
        case KS_MODULADOR_TRIFASICO:
        {
            double a=ks_senal(c,q->entradas[0],z),b=ks_senal(c,q->entradas[1],z),d=ks_senal(c,q->entradas[2],z);
            double bus=q->entradas[3]<0?q->p[1]:ks_senal(c,q->entradas[3],z);
            double margen=bus-(MAXIMO(a,MAXIMO(b,d))-MINIMO(a,MINIMO(b,d)));
            return m->modo?-margen:margen;
        }
        case KS_COMPARADOR:
        v=u-ks_senal(c,q->entradas[1],z);
        return m->modo?v:-v;
        default:
        return 1;
    }
}
static int proponer(ks_circuito *c,int id,const double *z) {
    Componente *m=&c->comp[id];
    ks_config *q=&m->cfg;
    double u=ks_senal(c,q->entradas[0],z);
    switch(q->tipo) {
        case KS_EXTERNO:
        if(m->externo&&m->externo->eventos_angulares) {
            double ang=z[m->estado+m->externo->base_sensores+2],u=fmod(ang-KS_PI_NUM/6,2*KS_PI_NUM);
            if(u<0)u+=2*KS_PI_NUM;
            if(ks_superficie(c,id,z)<-1e-10)return (int)floor(u/(KS_PI_NUM/3))%6;
        }
        return m->modo;
        case KS_HALL:
        return ks_superficie(c,id,z)<-1e-10?!m->modo:m->modo;
        case KS_INTERRUPTOR:
        return u>.5+1e-10?1:u<.5-1e-10?0:m->modo;
        case KS_CANAL_IGBT:
        if(!habilitado(c,m,z))return 0;
        /* fall through */ case KS_DIODO:case KS_SCR:if(ks_superficie(c,id,z)<-1e-10)return !m->modo;
        return m->modo;
        case KS_SATURACION:
        if(u<q->p[0]-1e-10)return -1;
        if(u>q->p[1]+1e-10)return 1;
        if(u>q->p[0]+1e-10&&u<q->p[1]-1e-10)return 0;
        return m->modo;
        case KS_MODULADOR_TRIFASICO:
        if(ks_superficie(c,id,z)<-1e-10)return !m->modo;
        return m->modo;
        case KS_COMPARADOR:
        u-=ks_senal(c,q->entradas[1],z);
        return u>1e-10?1:u< -1e-10?0:m->modo;
        default:
        return m->modo;
    }
}
static int valido(ks_circuito *c,const double *z) {
    int i;
    for(i=0;i<c->nc;i++)if(proponer(c,i,z)!=c->comp[i].modo)return 0;
    return 1;
}
/* §I.9 y §II.4.2: resolver conjuntamente la complementariedad evita
 * enumerar combinaciones al arrancar una máquina o cambiar varios canales.
 * Es sólo una propuesta: se valida de nuevo con las estampas ON/OFF exactas. */
static int complementariedad(ks_circuito *c,double t,int lado,double *z) {
    int i,n=0,rc=-1;
    int *seleccion=calloc((size_t)c->nc,sizeof(int)),*anteriores=malloc((size_t)c->nc*sizeof(int));
    double *previo=malloc((size_t)c->n*sizeof(double));
    if(!seleccion||!anteriores||!previo) {
        free(seleccion);
        free(anteriores);
        free(previo);
        return ks_error(c,"Sin memoria en complementariedad");
    }
    memcpy(previo,z,(size_t)c->n*sizeof(double));
    for(i=0;i<c->nc;i++) {
        Componente *m=&c->comp[i];
        ks_config *q=&m->cfg;
        anteriores[i]=m->modo;
        if(q->tipo!=KS_DIODO&&q->tipo!=KS_SCR&&q->tipo!=KS_CANAL_IGBT)continue;
        if(q->tipo==KS_CANAL_IGBT&&!habilitado(c,m,z)) {
            m->modo=0;
            continue;
        }
        if(q->tipo==KS_SCR&&!m->modo&&!habilitado(c,m,z))continue;
        if(q->p[0]*q->p[1]>=1)continue;
        seleccion[i]=1;
        n++;
    }
    if(!n)goto fin;
    c->complementarios=seleccion;
    rc=ks_consistente(c,t,lado,z);
    c->complementarios=NULL;
    if(rc)goto fin;
    for(i=0;i<c->nc;i++)if(seleccion[i]) {
        Componente *m=&c->comp[i];
        ks_config *q=&m->cfg;
        double v=potencial(c,q->nodos[0],z)-potencial(c,q->nodos[1],z);
        double a=z[m->rama]-q->p[1]*v,b=q->p[2]*(1-q->p[0]*q->p[1])-v+q->p[0]*z[m->rama];
        if(a>1e-10)m->modo=1;
        else if(b>1e-10)m->modo=0;
    }
    rc=ks_consistente(c,t,lado,z);
    fin:if(rc) {
        for(i=0;i<c->nc;i++)c->comp[i].modo=anteriores[i];
        memcpy(z,previo,(size_t)c->n*sizeof(double));
    }
    free(seleccion);
    free(anteriores);
    free(previo);
    return rc;
}
/* Respaldo acotado para modos cuyo candidato inicial resulta singular. No
 * regulariza matrices. Se busca una configuración físicamente consistente. */
static uint64_t hash_modos(const int *v,int n) {
    uint64_t h=1469598103934665603ULL;
    int i;
    for(i=0;i<n;i++) {
        h^=(uint64_t)(v[i]+2);
        h*=1099511628211ULL;
    }
    return h;
}
/* A5: actualización por superficies en la ruta principal; búsqueda BFS sólo
 * si una propuesta es singular. Presupuesto configurable, sin cota de diodos. */
static int buscar_modos(ks_circuito *c,double t,int lado,double *z) {
    size_t limite=(size_t)c->max_busqueda_modos,cabeza=0,cola=1,ntabla,slot;
    int n=0,i,j,rc=-1,*ids=NULL,*old=NULL,*vectores=NULL;
    size_t *tabla=NULL;
    double *copia=NULL;
    if(!limite)return -1;
    if(limite>SIZE_MAX/MAXIMO((size_t)c->nc,1)/sizeof(int)||limite>(SIZE_MAX-1)/2)return ks_error(c,"Búsqueda de modos no representable");
    ntabla=2*limite+1;
    ids=malloc((size_t)c->nc*sizeof(int));
    old=malloc((size_t)c->nc*sizeof(int));
    vectores=malloc(limite*(size_t)c->nc*sizeof(int));
    tabla=calloc(ntabla,sizeof(size_t));
    copia=malloc((size_t)c->n*sizeof(double));
    if(!ids||!old||!vectores||!tabla||!copia) {
        ks_error(c,"Sin memoria de búsqueda de modos");
        goto fin;
    }
    memcpy(copia,z,(size_t)c->n*sizeof(double));
    for(i=0;i<c->nc;i++) {
        old[i]=c->comp[i].modo;
        if(c->comp[i].cfg.tipo==KS_DIODO||c->comp[i].cfg.tipo==KS_CANAL_IGBT||c->comp[i].cfg.tipo==KS_SCR)ids[n++]=i;
    }
    memcpy(vectores,old,(size_t)c->nc*sizeof(int));
    tabla[hash_modos(old,c->nc)%ntabla]=1;
    while(cabeza<cola) {
        int *v=vectores+cabeza*(size_t)c->nc;
        int permitido=1;
        for(i=0;i<c->nc;i++)c->comp[i].modo=v[i];
        for(i=0;i<n;i++) {
            Componente *m=&c->comp[ids[i]];
            int candidato=v[ids[i]];
            if(m->cfg.tipo==KS_SCR&&old[ids[i]]&&!candidato&&copia[m->rama]>1e-10)permitido=0;
        }
        if(permitido) {
            memcpy(z,copia,(size_t)c->n*sizeof(double));
            int consistente=!ks_consistente(c,t,lado,z);
            /* Las compuertas se leen del candidato consistente del instante
             * actual, no de la copia anterior al flanco. Un SCR previamente
             * bloqueado tampoco puede enclavarse sin compuerta actual. */
            for(i=0;consistente&&i<n;i++) {
                Componente *m=&c->comp[ids[i]];
                if(m->cfg.tipo==KS_SCR&&!old[ids[i]]&&v[ids[i]]&&!habilitado(c,m,z))consistente=0;
            }
            if(consistente&&valido(c,z)) {
                c->error[0]=0;
                rc=0;
                goto fin;
            }
        }
        for(i=0;i<n&&cola<limite;i++) {
            int *nuevo=vectores+cola*(size_t)c->nc,duplicado=0;
            memcpy(nuevo,v,(size_t)c->nc*sizeof(int));
            j=ids[i];
            nuevo[j]=!nuevo[j];
            slot=(size_t)(hash_modos(nuevo,c->nc)%ntabla);
            while(tabla[slot]) {
                if(!memcmp(vectores+(tabla[slot]-1)*(size_t)c->nc,nuevo,(size_t)c->nc*sizeof(int))) {
                    duplicado=1;
                    break;
                }
                slot=(slot+1)%ntabla;
            }
            if(!duplicado) {
                tabla[slot]=cola+1;
                cola++;
            }
        }
        cabeza++;
    }
    for(i=0;i<c->nc;i++)c->comp[i].modo=old[i];
    memcpy(z,copia,(size_t)c->n*sizeof(double));
    if(n) {
        char causa[sizeof(c->error)];
        memcpy(causa,c->error,sizeof(causa));
        causa[sizeof(causa)-1]=0;
        ks_error(c,"%.1400s; sin modo admisible en t=%.17g tras %zu candidatos (presupuesto %zu)",causa[0]?causa:"Configuración inconsistente",t,cabeza,limite);
    }
    fin:free(ids);
    free(old);
    free(vectores);
    free(tabla);
    free(copia);
    return rc;
}
int ks_estabilizar(ks_circuito *c,double t,int lado,double *z,int registrar) {
    int it,i,j,rc=-1,cambio,*old,*hist;
    size_t n=(size_t)c->nc;
    if((size_t)c->max_iter_modos>SIZE_MAX/MAXIMO(n,1)/sizeof(int))return ks_error(c,"Historial de modos no representable");
    if(ks_reservar((void**)&c->modos_work,&c->cap_modos_work,((size_t)c->max_iter_modos+1)*n,sizeof(int)))return ks_error(c,"Sin memoria de modos");
    old=c->modos_work;hist=old+n;
    if(!old||!hist) {
        return ks_error(c,"Sin memoria de modos");
    }
    /* §I.10: las retenciones confirmadas pertenecen ya a t+. Se siembran
     * en el candidato antes de resolver restricciones; una copia t- nunca
     * debe bloquear una compuerta recién confirmada al buscar modos. */
    for(i=0;i<c->nc;i++) {
        Componente *m=&c->comp[i];
        int tipo=m->cfg.tipo;
        if(m->salida>=0) {
            if((tipo>=KS_PI&&tipo<=KS_TIEMPO_MUERTO)||tipo==KS_PLL)z[m->salida]=m->retenido;
            if(tipo==KS_HALL||tipo==KS_COMPARADOR)z[m->salida]=m->modo;
        }
        old[i]=m->modo;
    }
    for(it=0;it<c->max_iter_modos;it++) {
        if(ks_consistente(c,t,lado,z)&&complementariedad(c,t,lado,z)&&buscar_modos(c,t,lado,z))goto fin;
        cambio=0;
        for(i=0;i<c->nc;i++) {
            int v=proponer(c,i,z);
            hist[(size_t)it*n+i]=c->comp[i].modo;
            if(v!=c->comp[i].modo) {
                c->comp[i].modo=v;
                cambio=1;
            }
        }
        if(!cambio) {
            rc=0;
            break;
        }
        for(i=0;i<it;i++) {
            int igual=1;
            for(j=0;j<c->nc;j++)if(hist[(size_t)i*n+j]!=c->comp[j].modo) {
                igual=0;
                break;
            }
            if(igual) {
                ks_error(c,"Ciclo de modos en t=%.17g; revisar %s",t,c->comp[0].nombre);
                goto fin;
            }
        }
    }
    if(rc) {
        ks_error(c,"Iteración de modos no converge en t=%.17g",t);
        goto fin;
    }
    if(registrar)for(i=0;i<c->nc;i++)if(old[i]!=c->comp[i].modo&&ks_anotar(c,i,old[i],c->comp[i].modo,1)) {
        rc=-1;
        break;
    }
    fin:
    return rc;
}
int ks_programar(ks_circuito *c) {
    int i,j;
    for(i=0;i<c->nc;i++) {
        Componente *m=&c->comp[i];
        ks_config *q=&m->cfg;
        Evento e= {
            0
        };
        e.id=i;
        if((q->tipo>=KS_PI&&q->tipo<=KS_PWM)||q->tipo==KS_PLL) {
            e.tipo=q->tipo==KS_PWM?2:1;
            e.t=q->origen;
            if(ks_encolar(c,e))return -1;
        }
        if(q->tipo==KS_V||q->tipo==KS_I||q->tipo==KS_PAR||q->tipo==KS_VELOCIDAD||q->tipo==KS_CONSTANTE) {
            e.tipo=0;
            if(q->onda==KS_ESCALON) {
                e.t=q->p[2];
                if(ks_encolar(c,e))return -1;
            }
            if(q->onda==KS_PWL)for(j=0;j<q->na;j++) {
                e.t=m->a[j];
                if(ks_encolar(c,e))return -1;
            }
        }
    }
    return 0;
}
static int flanco(ks_circuito *c,int id,double t,double valor,int gen) {
    Evento e= {
        0
    };
    e.id=id;
    e.tipo=3;
    e.t=t;
    e.valor=valor;
    e.generacion=gen;
    return ks_encolar(c,e);
}
/* §IV.4: lee I_k, calcula raw y saturación, prepara I_(k+1). Sólo una
 * llamada por reloj confirmado. Todos los relojes simultáneos leen t-. */
int ks_eventos_tiempo(ks_circuito *c,double *previo) {
    c->cambio_evento=0;
    double eps=8*DBL_EPSILON*MAXIMO(1,fabs(c->t));
    while(c->ncola&&fabs(c->cola[0].t-c->t)<=eps) {
        Evento e=ks_extraer(c);
        Componente *m=&c->comp[e.id];
        ks_config *q=&m->cfg;
        double u=ks_senal(c,q->entradas[0],previo),v,raw,antes=m->retenido;
        int j;
        if(e.tipo==1) {
            switch(q->tipo) {
                case KS_PI:
                /* informe §IV.4, secuencia exacta. */ v=u-ks_senal(c,q->entradas[1],previo);
                raw=q->p[0]*v+m->memoria[0]+ks_senal(c,q->entradas[2],previo);
                m->retenido=MINIMO(q->p[4],MAXIMO(q->p[3],raw));
                m->memoria[0]+=q->periodo*(q->p[1]*v+q->p[2]*((q->entradas[3]<0?m->retenido:ks_senal(c,q->entradas[3],previo))-raw));
                break;
                case KS_PLL:
                {
                    /* §IV.11: SRF normalizado, frecuencia limitada y congelación
                     * de integrador sin tensión. Cada salida tiene el mismo reloj. */
                    double abc[3],ab[3],dq[3],amplitud,epsilon=0,omega;
                    for(j=0;j<3;j++)abc[j]=ks_senal(c,q->entradas[j],previo);
                    if(ks_clarke(abc,ab)||ks_park(ab,m->memoria[0],dq))return ks_error(c,"PLL: señal no finita");
                    amplitud=hypot(ab[0],ab[1]);
                    if(amplitud>=q->p[3])epsilon=dq[1]/amplitud;
                    raw=q->p[0]+q->p[1]*epsilon+m->memoria[1];
                    omega=amplitud<q->p[3]?m->memoria[2]:MINIMO(q->p[5],MAXIMO(q->p[4],raw));
                    m->memoria[2]=omega;
                    m->retenido=q->p[7]==0?m->memoria[0]:omega;
                    if(amplitud>=q->p[3]&&(omega==raw||(omega==q->p[5]&&epsilon<0)||(omega==q->p[4]&&epsilon>0)))m->memoria[1]+=q->periodo*q->p[2]*epsilon;
                    m->memoria[0]=fmod(m->memoria[0]+q->periodo*omega,2*KS_PI_NUM);
                    if(m->memoria[0]<0)m->memoria[0]+=2*KS_PI_NUM;
                    m->memoria[2]=omega;
                    break;
                }
                case KS_INTEGRADOR_DISCRETO:
                /* §IV.4: I0 se publica sin integrar en k=0. */ if(m->muestras) {
                    v=q->p[1]==0?m->entrada_previa:q->p[1]==1?u:.5*(u+m->entrada_previa);
                    m->retenido+=q->periodo*v;
                }
                m->entrada_previa=u;
                break;
                case KS_TRANSFERENCIA_DISCRETA:
                /* §IV.5: memorias de entradas y salidas separadas. */ raw=m->b[0]*u;
                for(j=1;j<q->nb;j++)raw+=m->b[j]*m->memoria[j-1];
                for(j=1;j<q->na;j++)raw-=m->a[j]*m->memoria[q->nb+j-1];
                m->retenido=raw/m->a[0];
                for(j=q->nb-1;j>0;j--)m->memoria[j]=m->memoria[j-1];
                for(j=q->na-1;j>0;j--)m->memoria[q->nb+j]=m->memoria[q->nb+j-1];
                m->memoria[0]=u;
                m->memoria[q->nb]=m->retenido;
                break;
                case KS_ZOH:
                /* §IV.6: retención entre muestras. */ m->retenido=u;
                break;
                case KS_RETARDO:
                /* §IV.7: memoria inicial explícita, d>=1. */ j=(int)q->p[0];
                m->retenido=m->memoria[j-1];
                for(j--;j>0;j--)m->memoria[j]=m->memoria[j-1];
                m->memoria[0]=u;
                break;
            }
            m->muestras++;
            e.indice++;
            e.t=q->origen+(double)e.indice*q->periodo;
            if(ks_encolar(c,e))return -1;
            if(ks_anotar(c,e.id,0,0,2))return -1;
        }
        else if(e.tipo==2) {
            /* §IV.8: duty retenido al inicio; extremos sin flancos redundantes. */ double d=MINIMO(1,MAXIMO(0,u)),base=q->origen+(double)e.indice*q->periodo;
            if(q->p[0]==0) {
                m->retenido=d>0;
                if(d>0&&d<1&&flanco(c,e.id,base+d*q->periodo,0,0))return -1;
            }
            else {
                m->retenido=d>=1;
                if(d>0&&d<1) {
                    if(flanco(c,e.id,base+.5*(1-d)*q->periodo,1,0)||flanco(c,e.id,base+.5*(1+d)*q->periodo,0,0))return -1;
                }
            }
            e.indice++;
            e.t=q->origen+(double)e.indice*q->periodo;
            if(ks_encolar(c,e))return -1;
        }
        else if(e.tipo==3) {
            if(q->tipo!=KS_TIEMPO_MUERTO||e.generacion==m->generacion)m->retenido=e.valor;
        }
        else {
            if(ks_onda_valor(m,c->t,-1)!=ks_onda_valor(m,c->t,1)|| ks_onda_derivada(m,c->t,-1)!=ks_onda_derivada(m,c->t,1))c->cambio_evento=1;
            if(ks_anotar(c,e.id,0,0,0))return -1;
        }
        if(antes!=m->retenido) {
            c->cambio_evento=1;
            if(ks_anotar(c,e.id,(int)antes,(int)m->retenido,3))return -1;
        }
    }
    return 0;
}
int ks_reaccionar_muerto(ks_circuito *c,const double *z) {
    int i,cambio=0;
    for(i=0;i<c->nc;i++) {
        Componente *m=&c->comp[i];
        if(m->cfg.tipo==KS_TIEMPO_MUERTO) {
            double u=ks_senal(c,m->cfg.entradas[0],z)>.5;
            if(u!=m->entrada_previa) {
                double antes=m->retenido;
                m->entrada_previa=u;
                m->generacion++;
                if(!u)m->retenido=0;
                else if(m->cfg.p[0]==0)m->retenido=1;
                else if(flanco(c,i,c->t+m->cfg.p[0],1,m->generacion))return -1;
                if(antes!=m->retenido) {
                    cambio=1;
                    if(ks_anotar(c,i,(int)antes,(int)m->retenido,3))return -1;
                }
            }
        }
    }
    return cambio;
}
