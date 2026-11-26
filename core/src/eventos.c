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
/* Respaldo acotado para modos cuyo candidato inicial resulta singular. No
 * regulariza matrices. Se busca una configuración físicamente consistente. */
static int buscar_modos(ks_circuito *c,double t,int lado,double *z) {
    int ids[12],n=0,i,mask,old[KS_MAX];
    double *copia=(double*)malloc((size_t)c->n*sizeof(double));
    if(!copia)return -1;
    memcpy(copia,z,(size_t)c->n*sizeof(double));
    for(i=0;i<c->nc;i++) {
        old[i]=c->comp[i].modo;
        if(c->comp[i].cfg.tipo==KS_DIODO||c->comp[i].cfg.tipo==KS_CANAL_IGBT||c->comp[i].cfg.tipo==KS_SCR) {
            if(n==12) {
                free(copia);
                return -1;
            }
            ids[n++]=i;
        }
    }
    for(mask=0;mask<(1<<n);mask++) {
        int permitido=1;
        for(i=0;i<n;i++) {
            Componente *m=&c->comp[ids[i]];
            int candidato=(mask>>i)&1;
            if(m->cfg.tipo==KS_SCR) {
                if(!old[ids[i]]&&candidato&&!habilitado(c,m,copia))permitido=0;
                if(old[ids[i]]&&!candidato&&copia[m->rama]>1e-10)permitido=0;
            }
        }
        if(!permitido)continue;
        for(i=0;i<n;i++)c->comp[ids[i]].modo=(mask>>i)&1;
        memcpy(z,copia,(size_t)c->n*sizeof(double));
        if(!ks_consistente(c,t,lado,z)&&valido(c,z)) {
            free(copia);
            c->error[0]=0;
            return 0;
        }
    }
    for(i=0;i<c->nc;i++)c->comp[i].modo=old[i];
    memcpy(z,copia,(size_t)c->n*sizeof(double));
    free(copia);
    return -1;
}
int ks_estabilizar(ks_circuito *c,double t,int lado,double *z,int registrar) {
    int it,i,old[KS_MAX],cambio,modos[64][KS_MAX];
    for(i=0;i<c->nc;i++)old[i]=c->comp[i].modo;
    for(it=0;it<64;it++) {
        if(ks_consistente(c,t,lado,z)&&buscar_modos(c,t,lado,z))return -1;
        cambio=0;
        for(i=0;i<c->nc;i++) {
            int v=proponer(c,i,z);
            modos[it][i]=c->comp[i].modo;
            if(v!=c->comp[i].modo) {
                c->comp[i].modo=v;
                cambio=1;
            }
        }
        if(!cambio)break;
        for(i=0;i<it;i++) {
            int j,igual=1;
            for(j=0;j<c->nc;j++)if(modos[i][j]!=c->comp[j].modo) {
                igual=0;
                break;
            }
            if(igual)return ks_error(c,"Ciclo de modos en t=%.17g; componente %s (§I.10)",t,c->comp[j?j-1:0].nombre);
        }
    }
    if(it==64)return ks_error(c,"Iteración de modos no converge en t=%.17g",t);
    if(registrar)for(i=0;i<c->nc;i++)if(old[i]!=c->comp[i].modo&&ks_anotar(c,i,old[i],c->comp[i].modo,1))return -1;
    return 0;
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
        if(q->tipo>=KS_PI&&q->tipo<=KS_PWM) {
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
                e.t=q->a[j];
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
                m->memoria[0]+=q->periodo*(q->p[1]*v+q->p[2]*(m->retenido-raw));
                break;
                case KS_INTEGRADOR_DISCRETO:
                /* §IV.4: I0 se publica sin integrar en k=0. */ if(m->muestras) {
                    v=q->p[1]==0?m->entrada_previa:q->p[1]==1?u:.5*(u+m->entrada_previa);
                    m->retenido+=q->periodo*v;
                }
                m->entrada_previa=u;
                break;
                case KS_TRANSFERENCIA_DISCRETA:
                /* §IV.5: memorias de entradas y salidas separadas. */ raw=q->b[0]*u;
                for(j=1;j<q->nb;j++)raw+=q->b[j]*m->memoria[j-1];
                for(j=1;j<q->na;j++)raw-=q->a[j]*m->memoria[16+j-1];
                m->retenido=raw/q->a[0];
                for(j=14;j>0;j--) {
                    m->memoria[j]=m->memoria[j-1];
                    m->memoria[16+j]=m->memoria[16+j-1];
                }
                m->memoria[0]=u;
                m->memoria[16]=m->retenido;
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
