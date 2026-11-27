#include "interno.h"
/* A2: el extremo y su lado se transportan, no se reconstruyen sumando mitades. */ static int integrar(ks_circuito *c,double t,const double *z,double fin,int metodo,int lado,double *out,double *tmp) {
    if(metodo==2) {
        double medio=t+(fin-t)/2;
        /* §I.7–I.8: a un ULP del final no existe un punto medio representable.
         * Un único Euler conserva el extremo canónico y evita un subpaso h=0. */
        if(medio<=t||medio>=fin)return ks_paso(c,t,z,fin,1,lado,out);
        if(ks_paso(c,t,z,medio,1,1,tmp))return -1;
        return ks_paso(c,medio,tmp,fin,1,lado,out);
    }
    return ks_paso(c,t,z,fin,metodo,lado,out);
}
int ks_iniciar(ks_circuito *c,const ks_opciones *p) {
    int i,j;
    if(ks_compilar(c))return -1;
    if(!p||p->tamano!=sizeof(*p)||p->metodo<0||p->metodo>1||!isfinite(p->paso_max)||p->paso_max<=0||p->paso_min<=0||p->paso_min>p->paso_max||p->tiempo_final<0||!isfinite(p->tiempo_final)||p->rtol<=0||p->atol_potencial<=0||p->atol_flujo<=0||p->atol_estado<=0||p->cache_max<0||p->cache_max>64||p->pasos_max<=0||p->tolerancia_evento<=0)return ks_error(c,"Opciones de solver inválidas");
    {
        const double valores[]= {
            p->rtol,p->atol_potencial,p->atol_flujo,p->atol_estado,p->paso_max,p->paso_min,p->tiempo_final,p->tolerancia_evento
        };
        for(i=0;i<8;i++)if(!isfinite(valores[i]))return ks_error(c,"Opción numérica no finita");
        if(p->adaptativo!=0&&p->adaptativo!=1)return ks_error(c,"adaptativo debe ser 0 o 1");
    }
    c->op=*p;
    if(ks_preparar_espacios(c))return -1;
    c->etapas_homotopia=0;c->gmin_homotopia=0;c->en_homotopia=0;c->ultimo_residuo=0;
    c->t=0;c->limite_anotado=0;c->aviso_interior=0;c->reusos_newton=0;
    c->h=p->paso_max;
    /* §I.7–I.8: al arrancar con IC impuestas y uniones rígidas, dos medios
     * Euler evitan el modo alternante de trapezoidal (L/Roff puede ser ns).
     * No se cambian estados, modelo ni tolerancias; Euler ya es estable. */
    c->reinicio=c->nshockley&&p->metodo==0;
    c->masa_comprobada=0;
    c->ncola=c->nreg=0;
    c->serie=c->uso=0;
    c->error[0]=0;
    memset(&c->estad,0,sizeof(c->estad));
    memset(c->rendimiento,0,sizeof(c->rendimiento));
    memcpy(c->z,c->ic,(size_t)c->n*sizeof(double));
    for(i=0;i<c->ncache;i++) {
        ks_lu_densa.liberar(&c->cache[i].sistema);ks_rango_liberar(&c->cache[i].rango);
        free(c->cache[i].modos);
    }
    free(c->cache);
    c->ncache=p->cache_max;
    c->cache=(Cache*)calloc((size_t)c->ncache,sizeof(Cache));
    if(c->ncache&&!c->cache){c->ncache=0;return ks_error(c,"Sin memoria de caché");}
    for(i=0;i<c->ncache;i++) {
        c->cache[i].modos=malloc(MAXIMO((size_t)c->nc,1)*sizeof(int));
        if(!c->cache[i].modos)return ks_error(c,"Sin memoria de modos de caché");
    }
    for(i=0;i<c->nc;i++) {
        Componente *m=&c->comp[i];
        m->modo=m->muestras=m->generacion=0;
        m->retenido=m->entrada_previa=0;
        if(m->nmem)memset(m->memoria,0,m->nmem*sizeof(double));
        if(m->cfg.tipo==KS_PI)m->memoria[0]=m->cfg.p[5];
        if(m->cfg.tipo==KS_PLL) {
            m->memoria[0]=m->cfg.p[6];
            m->memoria[2]=m->cfg.p[0];
        }
        if(m->cfg.tipo==KS_INTEGRADOR_DISCRETO)m->retenido=m->cfg.p[0];
        if(m->cfg.tipo==KS_RETARDO) {
            m->retenido=m->cfg.p[1];
            for(j=0;j<(int)m->nmem;j++)m->memoria[j]=m->cfg.p[1];
        }
    }
    if(ks_programar(c)||ks_preparar_resultado(c)||ks_estabilizar(c,0,-1,c->z,0))return -1;
    c->iniciado=1;
    if(c->ncola&&c->cola[0].t==0) {
        double *prev=(double*)malloc((size_t)c->n*sizeof(double));
        if(!prev)return ks_error(c,"Sin memoria");
        memcpy(prev,c->z,(size_t)c->n*sizeof(double));
        if(ks_registrar(c,-1)||ks_eventos_tiempo(c,prev)|| (c->cambio_evento&&ks_estabilizar(c,0,1,c->z,1))) {
            free(prev);
            return -1;
        }
        free(prev);
        i=ks_reaccionar_muerto(c,c->z);
        if(i<0||(i&&ks_estabilizar(c,0,1,c->z,1)))return -1;
        if(c->cambio_evento||i) {
            if(ks_registrar(c,1))return -1;
            c->reinicio=1;
        }
        else {
            c->resultado.filas=0;
            if(ks_registrar(c,0))return -1;
        }
    }
    else {
        if(ks_registrar(c,0))return -1;
        /* §IV.8: una compuerta inicial constante o Hall también inicia el
         * tiempo muerto aunque no exista ningún reloj/calendario en t=0. */
        i=ks_reaccionar_muerto(c,c->z);
        if(i<0)return -1;
        if(i) {
            c->resultado.filas--;
            if(ks_registrar(c,-1)||ks_estabilizar(c,0,1,c->z,1)||ks_registrar(c,1))return -1;
            c->reinicio=1;
        }
    }
    return 0;
}
/* §I.9: estimación por duplicación de pasos y norma RMS escalada sobre
 * estados físicos, con tolerancia por potencial/flujo/estado. El error de
 * restricciones se controla al resolver cada sistema y cada reinicio. */
static double error_paso(ks_circuito *c,const double *a,const double *b,const double *prev,int metodo) {
    int i,n=0;
    double suma=0;
    for(i=0;i<c->n;i++)if(c->dinamica[i]) {
        double atol=c->op.atol_estado,esc,v;
        int j;
        for(j=0;j<c->nc;j++) {
            Componente *m=&c->comp[j];
            if(m->cfg.tipo==KS_L&&m->rama==i)atol=c->op.atol_flujo;
            if((m->cfg.tipo==KS_C||m->cfg.tipo==KS_INERCIA)&&m->estado==i)atol=c->op.atol_potencial;
        }
        esc=atol+c->op.rtol*MAXIMO(fabs(prev[i]),fabs(b[i]));
        v=(b[i]-a[i])/(esc*(metodo?1:3));
        suma+=v*v;
        n++;
    }
    return n?sqrt(suma/n):0;
}
static void rechazar(ks_circuito *c,double h,double error,int motivo) {
    c->estad.pasos_rechazados++;
    if(!ks_anotar(c,-1,motivo,0,4)) {
        c->estad.eventos--;
        c->reg[c->nreg-1].paso=h;
        c->reg[c->nreg-1].error=error;
    }
}
int ks_avanzar(ks_circuito *c,double hasta) {
    if(!c)return -1;
    int n=c->n,i,rc=0;
    double *buf,*cand,*fino,*medio,*tmp,*raiz,*prev,*raices;
    int *activar,*modos_previos;
    size_t iter=0;
    if(!c->iniciado)return ks_error(c,"Simulación sin inicializar");
    if(hasta<c->t||hasta>c->op.tiempo_final||!isfinite(hasta))return ks_error(c,"Horizonte inválido");
    buf=(double*)malloc(7*(size_t)n*sizeof(double));
    raices=malloc((size_t)c->nc*sizeof(double));
    activar=calloc((size_t)c->nc,sizeof(int));
    modos_previos=malloc((size_t)c->nc*sizeof(int));
    if(!buf||!raices||!activar||!modos_previos) {
        free(buf);
        free(raices);
        free(activar);
        free(modos_previos);
        return ks_error(c,"Sin memoria");
    }
    cand=buf;
    fino=cand+n;
    medio=fino+n;
    tmp=medio+n;
    raiz=tmp+n;
    prev=raiz+n;
    uint64_t ultimo_aviso=UINT64_MAX;
    while(c->t<hasta) {
        if(c->observador&&c->estad.pasos_aceptados!=ultimo_aviso&&c->estad.pasos_aceptados%c->cada_progreso==0) {
            ultimo_aviso=c->estad.pasos_aceptados;
            if(c->observador(c->contexto_observador,c->t,c->op.tiempo_final)){rc=ks_error(c,"Simulación cancelada por el observador");break;}
        }
        double limite=hasta,h,fin,err=0,nuevo_h;
        int temporal=0,evento_id=-1,metodo=c->reinicio?2:c->op.metodo,lado=1;
        while(c->ncola && c->cola[0].tipo==3 && c->comp[c->cola[0].id].cfg.tipo==KS_TIEMPO_MUERTO && c->cola[0].generacion!=c->comp[c->cola[0].id].generacion)ks_extraer(c);
        if(++iter>(size_t)c->op.pasos_max) {
            rc=ks_error(c,"Límite de pasos excedido");
            break;
        }
        if(c->ncola&&c->cola[0].t<=limite) {
            limite=c->cola[0].t;
            temporal=1;
        }
        h=MINIMO(c->h,limite-c->t);
        {
            double seguro=ks_limite_superficies(c,c->z);
            if(h>seguro){
                h=seguro;
                if(!c->limite_anotado){if(ks_anotar(c,-1,0,0,6)){rc=-1;break;}c->reg[c->nreg-1].paso=c->op.paso_max;c->reg[c->nreg-1].error=seguro;c->limite_anotado=1;}
            }
        }
        /* A1: disponer de un evento futuro no significa haberlo alcanzado. */ temporal=temporal&&c->t+h>=limite;
        if(h<=0) {
            rc=ks_error(c,"Calendario estancado en %.17g",c->t);
            break;
        }
        fin=temporal?limite:c->t+h;
        h=fin-c->t;
        if(temporal)lado=-1;
        if(integrar(c,c->t,c->z,fin,metodo,lado,cand,tmp)) {
            rechazar(c,h,INFINITY,0);
            c->h=h*.5;
            if(c->h<c->op.paso_min) {
                rc=ks_error(c,"Sistema singular o Newton no converge en t=%.17g; apertura inductiva/topología inadmisible",c->t);
                break;
            }
            continue;
        }
        if(c->op.adaptativo) {
            double mitad=c->t+h/2;
            /* §I.9: sin mitad representable se compara Euler con trapecio en
             * el intervalo completo. El estimador O(h²) es conservador; no
             * se altera la norma ni se acepta un paso sin comprobar error. */
            if(mitad<=c->t||mitad>=fin) {
                if(integrar(c,c->t,c->z,fin,metodo==0?1:0,lado,fino,tmp))err=10;
                else err=error_paso(c,cand,fino,c->z,1);
            }
            else if(integrar(c,c->t,c->z,mitad,metodo,1,medio,tmp)||integrar(c,mitad,medio,fin,metodo,lado,fino,tmp)) {
                err=10;
            }
            else err=error_paso(c,cand,fino,c->z,metodo);
            if(err>1) {
                rechazar(c,h,err,1);
                c->h=h*MAXIMO(.1,.8*pow(err,-1.0/(metodo?2:3)));
                if(c->h<c->op.paso_min) {
                    rc=ks_error(c,"Tolerancia inalcanzable en t=%.17g",c->t);
                    break;
                }
                continue;
            }
            /* Se conserva el paso completo para que localizar raíces use la misma trayectoria. */
        }
        nuevo_h=c->op.adaptativo?MINIMO(c->op.paso_max,h*MINIMO(2,MAXIMO(.5,.9*pow(MAXIMO(err,1e-12),-1.0/(metodo?2:3))))):c->op.paso_max;
        /* Hito 2 / §I.10: una sola búsqueda agrupada sobre salida densa.
         * El localizador original queda de respaldo para índice superior,
         * callbacks temporales o una corrección física que no converja. */
        int localizado=ks_localizar_denso(c,c->t,c->z,&fin,metodo,&temporal,cand,tmp,activar,&evento_id);
        if(localizado==2) {
            if(ks_anotar(c,evento_id,0,0,5)){rc=-1;break;}
            c->reg[c->nreg-1].paso=h;c->h=h/2;
            if(c->h<c->op.paso_min){rc=ks_error(c,"Superficie no resuelta: cruces interiores en t=%.17g; reducir paso_min",c->t);break;}
            continue;
        }
        if(localizado<0){rc=-1;break;}
        if(localizado) {
        /* §I.10: reintegración desde el estado confirmado, jamás interpolación
   * lineal de corrientes. Se busca la primera superficie que invalida el modo. */
        {
            double primero=h+1;
            for(i=0;i<c->nc;i++) {
                raices[i]=INFINITY;
                activar[i]=0;
            }
            for(i=0;i<c->nc;i++) {
                double g0=ks_superficie(c,i,c->z),g1=ks_superficie(c,i,cand);
                if(g0>=-1e-10&&g1< -1e-10) {
                    double lo=0,hi=h;
                    int it;
                    for(it=0;it<80&&hi-lo>MINIMO(c->op.tolerancia_evento,1e-13);it++) {
                        double mid=.5*(lo+hi);
                        if(integrar(c,c->t,c->z,c->t+mid,metodo,1,raiz,tmp)) {
                            rc=-1;
                            break;
                        }
                        if(ks_superficie(c,i,raiz)<0)hi=mid;
                        else lo=mid;
                    }
                    if(rc)break;
                    raices[i]=hi;
                    if(hi<primero) {
                        primero=hi;
                        evento_id=i;
                    }
                }
            }
            if(rc)break;
            if(evento_id>=0) {
                /* A3: todas las raíces del grupo se proponen antes de estabilizar. */ for(i=0;i<c->nc;i++)if(isfinite(raices[i])&&raices[i]-primero<=c->op.tolerancia_evento)activar[i]=1;
                if(!(temporal&&h-primero<=c->op.tolerancia_evento)) {
                    h=primero;
                    fin=c->t+h;
                    temporal=0;
                }
                if(integrar(c,c->t,c->z,fin,metodo,1,cand,tmp)) {
                    rc=-1;
                    break;
                }
            }
        }
        }
        h=fin-c->t;
#ifdef KS_DIAG_RENDIMIENTO
        if(iter%1000==0)fprintf(stderr,"iter=%zu t=%.17g fin=%.17g evento=%s modo=%d g0=%.12g g1=%.12g\n",iter,c->t,fin,evento_id<0?"calendario":c->comp[evento_id].nombre,evento_id<0?-1:c->comp[evento_id].modo,evento_id<0?0:ks_superficie(c,evento_id,c->z),evento_id<0?0:ks_superficie(c,evento_id,cand));
#endif
        memcpy(c->z,cand,(size_t)n*sizeof(double));
        c->t=fin;
        c->estad.pasos_aceptados++;
        c->h=nuevo_h;
        c->reinicio=0;
        if(evento_id>=0||temporal) {
            int antes,cambio_real=0;
            for(i=0;i<c->nc;i++)modos_previos[i]=c->comp[i].modo;
            memcpy(prev,c->z,(size_t)n*sizeof(double));
            if(ks_registrar(c,-1)) {
                rc=-1;
                break;
            }
            for(i=0;i<c->nc;i++)if(activar[i]) {
                Componente *m=&c->comp[i];
                antes=m->modo;
                if(m->cfg.tipo==KS_SATURACION) {
                    double u=ks_senal(c,m->cfg.entradas[0],cand);
                    m->modo=antes?0:(u>m->cfg.p[1]?1:-1);
                }
                else if(m->cfg.tipo==KS_EXTERNO&&m->externo&&m->externo->eventos_angulares) {
                    double w=cand[m->estado+m->externo->base_sensores+1];
                    m->modo=(antes+(w>=0?1:5))%6;
                }
                else m->modo=!m->modo;
            }
            if(temporal&&ks_eventos_tiempo(c,prev)) {
                rc=-1;
                break;
            }
            if(evento_id<0&&temporal&&!c->cambio_evento) {
                /* El reloj confirmó sus memorias, pero no cambió las ecuaciones. */ c->resultado.filas--;
                if(ks_registrar(c,0)) {
                    rc=-1;
                    break;
                }
                continue;
            }
            if(ks_estabilizar(c,c->t,1,c->z,0)) {
                rc=-1;
                break;
            }
            i=ks_reaccionar_muerto(c,c->z);
            if(i<0||(i&&ks_estabilizar(c,c->t,1,c->z,0))) {
                rc=-1;
                break;
            }
            cambio_real=(temporal&&c->cambio_evento)||i>0;
            for(i=0;i<c->nc;i++)if(modos_previos[i]!=c->comp[i].modo) {
                cambio_real=1;
                if(ks_anotar(c,i,modos_previos[i],c->comp[i].modo,1))rc=-1;
            }
            if(!cambio_real) {
                c->resultado.filas--;
                if(ks_registrar(c,0))rc=-1;
                if(rc)break;
                continue;
            }
            if(rc||ks_registrar(c,1)) {
                rc=-1;
                break;
            }
            c->reinicio=1;
        }
        else if(ks_registrar(c,0)) {
            rc=-1;
            break;
        }
    }
    if(!rc&&c->observador&&c->observador(c->contexto_observador,c->t,c->op.tiempo_final))rc=ks_error(c,"Simulación cancelada por el observador");
    free(buf);
    free(raices);
    free(activar);
    free(modos_previos);
    if(rc) {
        c->iniciado=0;
        if(!c->error[0])ks_error(c,"Falló la integración o localización de eventos en t=%.17g",c->t);
    }
    return rc;
}
ks_resultado *ks_simular(ks_circuito *c,const ks_opciones *p) {
    if(ks_iniciar(c,p)||ks_avanzar(c,p->tiempo_final))return NULL;
    return &c->resultado;
}
const ks_resultado *ks_resultados(const ks_circuito *c) {
    return c?&c->resultado:NULL;
}
void ks_estadistica(const ks_circuito *c,ks_estadisticas *s) {
    if(c&&s)*s=c->estad;
}
ks_estado *ks_guardar(const ks_circuito *c) {
    ks_estado *s;
    if(!c||!c->iniciado)return NULL;
    s=(ks_estado*)calloc(1,sizeof(*s));
    if(!s)return NULL;
    s->dueno=c;
    s->n=c->n;
    s->t=c->t;
    s->h=c->h;
    s->reinicio=c->reinicio;
    s->serie=c->serie;
    s->estad=c->estad;
    memcpy(s->rendimiento,c->rendimiento,sizeof(c->rendimiento));
    s->ncola=c->ncola;
    s->nreg=c->nreg;
    s->filas=c->resultado.filas;
    s->op=c->op;
    s->nc=c->nc;
    memcpy(s->newton_limites,c->newton_limites,sizeof(s->newton_limites));s->ultimo_residuo=c->ultimo_residuo;s->etapas_homotopia=c->etapas_homotopia;
    s->aviso_interior=c->aviso_interior;s->limite_anotado=c->limite_anotado;s->newton_sin_reuso=c->newton_sin_reuso;s->reusos_newton=c->reusos_newton;
    s->ncache=c->ncache;s->uso=c->uso;
    s->nr_valido=c->nr_valido;s->nr_metodo=c->nr_metodo;s->nr_h=c->nr_h;s->nr_firma=c->nr_firma;
    s->nr_modos=calloc(MAXIMO((size_t)c->nc,1),sizeof(int));
    if(!s->nr_modos||ks_copiar_cache(&s->cache,c->cache,c->ncache,c->nc)||
       (s->nr_valido&&ks_copiar_lineal(&s->nr,&c->w_paso.lu))){ks_liberar_estado(s);return NULL;}
    if(s->nr_valido)memcpy(s->nr_modos,c->w_paso.indices,(size_t)c->nc*sizeof(int));
    s->comp=calloc(MAXIMO((size_t)c->nc,1),sizeof(Componente));
    if(!s->comp) {
        ks_liberar_estado(s);
        return NULL;
    }
    for(int i=0;i<c->nc;i++) {
        s->comp[i]=c->comp[i];
        s->comp[i].memoria=NULL;
        if(c->comp[i].nmem) {
            s->comp[i].memoria=malloc(c->comp[i].nmem*sizeof(double));
            if(!s->comp[i].memoria) {
                ks_liberar_estado(s);
                return NULL;
            }
            memcpy(s->comp[i].memoria,c->comp[i].memoria,c->comp[i].nmem*sizeof(double));
        }
    }
    s->z=(double*)malloc((size_t)c->n*sizeof(double));
    s->cola=(Evento*)malloc(MAXIMO(c->ncola,1)*sizeof(Evento));
    s->historial=malloc(MAXIMO(s->filas,1)*(size_t)c->resultado.columnas*sizeof(double));
    s->registro=malloc(MAXIMO(s->nreg,1)*sizeof(Registro));
    if(!s->z||!s->cola||!s->historial||!s->registro) {
        ks_liberar_estado(s);
        return NULL;
    }
    memcpy(s->z,c->z,(size_t)c->n*sizeof(double));
    memcpy(s->cola,c->cola,c->ncola*sizeof(Evento));
    memcpy(s->historial,c->resultado.datos,s->filas*(size_t)c->resultado.columnas*sizeof(double));
    if(s->nreg)memcpy(s->registro,c->reg,s->nreg*sizeof(Registro));
    return s;
}
int ks_restaurar(ks_circuito *c,const ks_estado *s) {
    int i;
    Cache *cache=NULL;Lineal nr={0};
    if(!c||!s||s->dueno!=c||s->n!=c->n||s->nc!=c->nc)return ks_error(c,"Estado de otro circuito o historial incompatible");
    if(c->resultado.capacidad<s->filas) {
        double *v=realloc(c->resultado.datos,s->filas*(size_t)c->resultado.columnas*sizeof(double));
        if(!v)return ks_error(c,"Sin memoria para restaurar resultados");
        c->resultado.datos=v;
        c->resultado.capacidad=s->filas;
    }
    if(c->capreg<s->nreg) {
        Registro *v=realloc(c->reg,s->nreg*sizeof(Registro));
        if(!v)return ks_error(c,"Sin memoria para restaurar bitácora");
        c->reg=v;
        c->capreg=s->nreg;
    }
    if(c->capcola<s->ncola) {
        Evento *p=(Evento*)realloc(c->cola,s->ncola*sizeof(Evento));
        if(!p)return ks_error(c,"Sin memoria");
        c->cola=p;
        c->capcola=s->ncola;
    }
    if(ks_copiar_cache(&cache,s->cache,s->ncache,s->nc))return ks_error(c,"Sin memoria para restaurar caché");
    if(s->nr_valido&&ks_copiar_lineal(&nr,&s->nr)){ks_liberar_cache(cache,s->ncache);ks_lu_densa.liberar(&nr);return ks_error(c,"Sin memoria para restaurar Newton");}
    ks_liberar_cache(c->cache,c->ncache);c->cache=cache;c->ncache=s->ncache;c->uso=s->uso;
    if(s->nr_valido){ks_lu_densa.liberar(&c->w_paso.lu);c->w_paso.lu=nr;memcpy(c->w_paso.indices,s->nr_modos,(size_t)c->nc*sizeof(int));}
    memcpy(c->newton_limites,s->newton_limites,sizeof(c->newton_limites));c->ultimo_residuo=s->ultimo_residuo;c->etapas_homotopia=s->etapas_homotopia;c->en_homotopia=0;c->gmin_homotopia=0;
    c->aviso_interior=s->aviso_interior;c->limite_anotado=s->limite_anotado;c->newton_sin_reuso=s->newton_sin_reuso;c->reusos_newton=s->reusos_newton;
    c->t=s->t;
    c->h=s->h;
    c->reinicio=s->reinicio;
    c->serie=s->serie;
    c->nr_valido=s->nr_valido;c->nr_metodo=s->nr_metodo;c->nr_h=s->nr_h;c->nr_firma=s->nr_firma;
    c->estad=s->estad;
    memcpy(c->rendimiento,s->rendimiento,sizeof(c->rendimiento));
    c->ncola=s->ncola;
    c->nreg=s->nreg;
    c->resultado.filas=s->filas;
    c->op=s->op;
    c->iniciado=1;
    c->error[0]=0;
    memcpy(c->z,s->z,(size_t)c->n*sizeof(double));
    for(i=0;i<c->nc;i++) {
        double *dest=c->comp[i].memoria;
        c->comp[i]=s->comp[i];
        c->comp[i].memoria=dest;
        if(c->comp[i].nmem)memcpy(dest,s->comp[i].memoria,c->comp[i].nmem*sizeof(double));
    }
    memcpy(c->cola,s->cola,s->ncola*sizeof(Evento));
    memcpy(c->resultado.datos,s->historial,s->filas*(size_t)c->resultado.columnas*sizeof(double));
    if(s->nreg)memcpy(c->reg,s->registro,s->nreg*sizeof(Registro));
    return 0;
}
void ks_liberar_estado(ks_estado *s) {
    if(s) {
        if(s->comp)for(int i=0;i<s->nc;i++)free(s->comp[i].memoria);
        free(s->comp);
        free(s->z);
        free(s->cola);
        free(s->historial);
        free(s->registro);
        ks_liberar_cache(s->cache,s->ncache);ks_lu_densa.liberar(&s->nr);free(s->nr_modos);
        free(s);
    }
}

int ks_contadores_rendimiento(const ks_circuito *c,uint64_t *v,size_t cantidad) {
    if(!c||!v||cantidad<6)return -1;
    memcpy(v,c->rendimiento,sizeof(c->rendimiento));return 0;
}

int ks_newton_sin_reuso(ks_circuito *c,int activo) {
    if(!c)return -1;
    if(activo!=0&&activo!=1)return ks_error(c,"newton_sin_reuso debe ser 0 o 1");
    if(c->newton_sin_reuso!=activo)c->nr_valido=0;
    c->newton_sin_reuso=activo;return 0;
}
int ks_reutilizaciones_newton(const ks_circuito *c,uint64_t *cantidad) {
    if(!c||!cantidad)return -1;
    *cantidad=c->reusos_newton;return 0;
}

int ks_limites_newton(ks_circuito *c,int paso,int algebraico,int consistencia,int continuacion) {
    if(!c)return -1;
    if(paso<1||paso>1000000||algebraico<1||algebraico>1000000||consistencia<1||consistencia>1000000||continuacion<0||continuacion>1000000)return ks_error(c,"Límites Newton inválidos");
    c->newton_limites[0]=paso;c->newton_limites[1]=algebraico;c->newton_limites[2]=consistencia;c->newton_limites[3]=continuacion;c->nr_valido=0;return 0;
}
int ks_diagnostico_newton(const ks_circuito *c,uint64_t *etapas,double *gmin,double *residuo) {
    if(!c||!etapas||!gmin||!residuo)return -1;
    *etapas=c->etapas_homotopia;*gmin=c->gmin_homotopia;*residuo=c->ultimo_residuo;return 0;
}

int ks_observar_progreso(ks_circuito *c,ks_observador_progreso fn,void *contexto,uint32_t cada) {
    if(!c)return -1;
    if(fn&&!cada)return ks_error(c,"Frecuencia de progreso debe ser positiva");
    c->observador=fn;c->contexto_observador=contexto;c->cada_progreso=cada;return 0;
}
