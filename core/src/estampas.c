#include "interno.h"
/* Cada rama respeta v=vp-vn e i de p a n (§I.2, §II.1).
 * E sólo tiene filas de estados explícitos. No se invierte E (§I.4). */
static void poner(double *a,int n,int i,int j,double v) {
    if(a&&i>=0&&j>=0)a[i*n+j]+=v;
}
static void incidencia(double *k,int n,int a,int b,int i) {
    poner(k,n,a,i,1);
    poner(k,n,b,i,-1);
}
static void tension(double *k,int n,int row,int a,int b,double v) {
    poner(k,n,row,a,v);
    poner(k,n,row,b,-v);
}
static void conductancia(double *k,int n,int a,int b,double g) {
    tension(k,n,a,a,b,g);
    tension(k,n,b,a,b,-g);
}
static int nodo(ks_circuito *c,int i) {
    return i<0?-1:c->nodos[i].z;
}
double ks_onda_valor(const Componente *m,double t,int lado) {
    const ks_config *q=&m->cfg;
    int j;
    double a=q->p[0];
    switch(q->onda) {
        case KS_DC:
        return a;
        case KS_SENO_PICO:
        case KS_SENO_RMS:
        return a*(q->onda==KS_SENO_RMS?sqrt(2.0):1)*sin(2*KS_PI_NUM*q->p[1]*t+q->p[2])+q->p[3];
        case KS_ESCALON:
        /* Coincidencia a precisión de máquina, coherente con el calendario. */ if(fabs(t-q->p[2])<=8*DBL_EPSILON*MAXIMO(1,MAXIMO(fabs(t),fabs(q->p[2]))))return lado<0?a:q->p[1];
        return t<q->p[2]?a:q->p[1];
        case KS_PWL:
        if(t<=m->a[0])return m->b[0];
        for(j=1;j<q->na;j++)if(t<=m->a[j])return m->b[j-1]+(m->b[j]-m->b[j-1])*(t-m->a[j-1])/(m->a[j]-m->a[j-1]);
        return m->b[q->na-1];
        default:
        return 0;
    }
}
double ks_onda_derivada(const Componente *m,double t,int lado) {
    const ks_config *q=&m->cfg;
    int j;
    if(q->onda==KS_SENO_PICO||q->onda==KS_SENO_RMS)return q->p[0]*(q->onda==KS_SENO_RMS?sqrt(2.0):1)*2*KS_PI_NUM*q->p[1]*cos(2*KS_PI_NUM*q->p[1]*t+q->p[2]);
    if(q->onda==KS_PWL)for(j=1;j<q->na;j++)if((t<m->a[j]||(t==m->a[j]&&lado<0))&&t>=m->a[j-1])return(m->b[j]-m->b[j-1])/(m->a[j]-m->a[j-1]);
    return 0;
}
void ks_estampar_directo(ks_circuito *c,double t,int lado,double *e,double *k,double *b) {
    int n=c->n,id,j;
    if(e)memset(e,0,(size_t)n*n*sizeof(double));
    memset(k,0,(size_t)n*n*sizeof(double));
    memset(b,0,(size_t)n*sizeof(double));
    for(id=0;id<c->nc;id++) {
        Componente *m=&c->comp[id];
        ks_config *q=&m->cfg;
        int a=nodo(c,q->nodos[0]),d=nodo(c,q->nodos[1]),r=m->rama,x=m->estado,y=m->salida,u=q->entradas[0]<0?-1:c->comp[q->entradas[0]].salida;
        double v=ks_onda_valor(m,t,lado);
        if(q->tipo==KS_EXTERNO) {
            ModeloExterno *ext=m->externo;
            int j,l,local=ext->contrato.puertos+ext->contrato.internas;
            for(j=0;j<local;j++) {
                int row=ext->mapa[j];
                if(row>=0)b[row]+=ext->b[j];
                for(l=0;l<local;l++) {
                    poner(e,n,row,ext->mapa[l],ext->E[j*local+l]);
                    poner(k,n,row,ext->mapa[l],ext->K[j*local+l]);
                }
            }
            continue;
        }
        switch(q->tipo) {
            case KS_R:
            /* §II.2.1: R [ohm] > 0. */ conductancia(k,n,a,d,1/q->p[0]);
            break;
            case KS_FRICCION:
            /* §III.4: B [N m s/rad], disipación B*w². */ conductancia(k,n,a,d,q->p[0]);
            break;
            case KS_C:
            case KS_INERCIA:
            /* §II.2.2 / §III.4: C*dx=i o J*dw=par. */ incidencia(k,n,a,d,r);
            tension(k,n,r,a,d,1);
            poner(k,n,r,x,-1);
            poner(e,n,x,x,q->p[0]);
            poner(k,n,x,r,-1);
            break;
            case KS_L:
            /* §II.2.2: L [H], i estado; signo L*di-v=0. */ incidencia(k,n,a,d,r);
            poner(e,n,r,r,q->p[0]);
            tension(k,n,r,a,d,-1);
            break;
            case KS_V:
            case KS_VELOCIDAD:
            case KS_AMPERIMETRO:
            /* §II.2.1 / §III.4. */ incidencia(k,n,a,d,r);
            tension(k,n,r,a,d,1);
            if(u>=0)poner(k,n,r,u,-1);
            else b[r]=q->tipo==KS_AMPERIMETRO?0:v;
            if(y>=0) {
                poner(k,n,y,y,1);
                poner(k,n,y,r,-1);
            }
            break;
            case KS_I:
            case KS_PAR:
            /* §II.2.1: fuente p->n; par inyectado se orienta referencia->eje. */ if(u>=0) {
                poner(k,n,a,u,1);
                poner(k,n,d,u,-1);
            }
            else {
                if(a>=0)b[a]-=v;
                if(d>=0)b[d]+=v;
            }
            break;
            case KS_TRANSFORMADOR:
            /* §II.3.1: v1=n*v2; n*i1+i2=0. n con polaridad. */ j=m->rama2;
            incidencia(k,n,a,d,r);
            incidencia(k,n,nodo(c,q->nodos[2]),nodo(c,q->nodos[3]),j);
            tension(k,n,r,a,d,1);
            tension(k,n,r,nodo(c,q->nodos[2]),nodo(c,q->nodos[3]),-q->p[0]);
            poner(k,n,j,r,q->p[0]);
            poner(k,n,j,j,1);
            break;
            case KS_INTERRUPTOR:
            case KS_DIODO:
            case KS_SCR:
            case KS_CANAL_IGBT:
            /* §I.5, §II.4.1–2, §II.5.1–3: dimensión fija. */ incidencia(k,n,a,d,r);
            if(c->complementarios&&c->complementarios[id])break;
            if(m->modo) {
                tension(k,n,r,a,d,1);
                poner(k,n,r,r,-q->p[0]);
                b[r]=q->tipo==KS_INTERRUPTOR?0:q->p[2]*(1-q->p[0]*q->p[1]);
            }
            else {
                poner(k,n,r,r,1);
                tension(k,n,r,a,d,-q->p[1]);
            }
            break;
            case KS_SHOCKLEY:
            /* §II.4.3: v=vj+Rs*i, i=Is*(exp(vj/nVT)-1), residual abajo. */ incidencia(k,n,a,d,r);
            tension(k,n,r,a,d,1);
            poner(k,n,r,r,-q->p[3]);
            poner(k,n,r,x,-1);
            poner(k,n,x,r,1);
            break;
            case KS_EJE:
            /* §III.4: x=theta1-theta2, dx=w1-w2; par=k*x+c*(w1-w2). */ incidencia(k,n,a,d,r);
            poner(k,n,r,r,1);
            poner(k,n,r,x,-q->p[0]);
            tension(k,n,r,a,d,-q->p[1]);
            poner(e,n,x,x,1);
            tension(k,n,x,a,d,-1);
            break;
            case KS_VOLTIMETRO:
            case KS_SENSOR_VELOCIDAD:
            /* §II.1 / §III.4: puerto de señal sin carga. */ poner(k,n,y,y,1);
            tension(k,n,y,a,d,-1);
            break;
            case KS_SENSOR_ANGULO:
            /* §III.4: theta'=w, theta0=p0 [rad]. */ poner(e,n,y,y,1);
            tension(k,n,y,a,d,-1);
            break;
            case KS_CONSTANTE:
            /* §IV.2: fuente de señal configurable DC/seno/escalón/PWL. */ poner(k,n,y,y,1);
            b[y]=v;
            break;
            case KS_GANANCIA:
            /* §IV.2: y=K*u. */ poner(k,n,y,y,1);
            poner(k,n,y,u,-q->p[0]);
            break;
            case KS_SUMA:
            /* §IV.2: hasta ocho pesos explícitos. */ poner(k,n,y,y,1);
            for(j=0;j<8;j++)if(q->entradas[j]>=0)poner(k,n,y,c->comp[q->entradas[j]].salida,-q->p[j]);
            break;
            case KS_PRODUCTO:
            /* §IV.2: residual y-u*v y jacobiano exacto. */ poner(k,n,y,y,1);
            break;
            case KS_INTEGRADOR:
            /* §IV.2: estado global; nunca se actualiza desde una evaluación. */ poner(e,n,y,y,1);
            poner(k,n,y,u,-1);
            break;
            case KS_TRANSFERENCIA:
            {
                /* §IV.2: canónica controlable, coeficientes descendentes. */ int o=m->orden;
                double den=m->a[0],directo=q->nb==q->na?m->b[0]/den:0;
                poner(k,n,y,y,1);
                poner(k,n,y,u,-directo);
                for(j=0;j<o;j++) {
                    int bi=q->nb-1-j;
                    double bj=bi>=0?m->b[bi]/den:0;
                    poner(k,n,y,x+j,-(bj-directo*m->a[o-j]/den));
                    poner(e,n,x+j,x+j,1);
                    if(j<o-1)poner(k,n,x+j,x+j+1,-1);
                    else {
                        int l;
                        for(l=0;l<o;l++)poner(k,n,x+j,x+l,m->a[o-l]/den);
                        poner(k,n,x+j,u,-1);
                    }
                }
                break;
            }
            case KS_CLARKE:
            /* §III.2: salida escalar 0=alfa,1=beta,2=cero. */ poner(k,n,y,y,1);
            for(j=0;j<3;j++) {
                double peso=q->p[0]==0?(j==0?2.0/3:-1.0/3):q->p[0]==1?(j==0?0:j==1?1/sqrt(3.0):-1/sqrt(3.0)):1.0/3;
                int entrada=q->entradas[j]<0?-1:c->comp[q->entradas[j]].salida;
                poner(k,n,y,entrada,-peso);
            }
            break;
            case KS_SENSOR_MAQUINA:
            {
                Componente *origen=&c->comp[(int)q->p[1]];
                poner(k,n,y,y,1);
                poner(k,n,y,origen->estado+origen->externo->base_sensores+(int)q->p[0],-1);
                break;
            }
            case KS_HALL:
            poner(k,n,y,y,1);
            b[y]=m->modo;
            break;
            case KS_PARK:
            case KS_INVERSA_PARK:
            case KS_MODULADOR_TRIFASICO:
            /* §III.2 / §IV.9: residual y jacobiano en ks_no_lineal. */ poner(k,n,y,y,1);
            break;
            case KS_PI:
            case KS_INTEGRADOR_DISCRETO:
            case KS_TRANSFERENCIA_DISCRETA:
            case KS_ZOH:
            case KS_RETARDO:
            case KS_PWM:
            case KS_TIEMPO_MUERTO:
            poner(k,n,y,y,1);
            b[y]=m->retenido;
            break;
            case KS_SATURACION:
            /* §IV.2: modo -1/0/+1 con superficies en ambos límites. */ poner(k,n,y,y,1);
            if(m->modo==0)poner(k,n,y,u,-1);
            else b[y]=q->p[m->modo<0?0:1];
            break;
            case KS_COMPARADOR:
            /* §IV.2: empate conserva modo; eventos de estado. */ poner(k,n,y,y,1);
            b[y]=m->modo;
            break;
            default:
            /* §IV.4–8: salidas discretas retenidas hasta confirmar su reloj. */ poner(k,n,y,y,1);
            b[y]=m->retenido;
            break;
        }
    }
    for(id=0;id<c->nac;id++) {
        Acoplamiento *q=&c->acop[id];
        Componente *a=&c->comp[q->a],*d=&c->comp[q->b];
        double mut=q->k*sqrt(a->cfg.p[0]*d->cfg.p[0]);
        poner(e,n,a->rama,d->rama,mut);
        poner(e,n,d->rama,a->rama,mut);
    }
}
/* Continuación C1 de exp en x=40; misma función y derivada en residual/J (§II.4.3).
 * No recorta el residual con un jacobiano incompatible. */
static double exponencial(double x,double *d) {
    if(x>40) {
        *d=exp(40);
        return *d*(1+x-40);
    }
    if(x< -40) {
        double s=1-40-x;
        *d=exp(-40)/(s*s);
        return exp(-40)/s;
    }
    *d=exp(x);
    return *d;
}
int ks_exponencial_limitada(double x,double *valor,double *derivada) {
    if(!isfinite(x)||!valor||!derivada)return -1;
    *valor=exponencial(x,derivada);
    return isfinite(*valor)&&isfinite(*derivada)?0:-1;
}
void ks_no_lineal(ks_circuito *c,double t,const double *z,double *r,double *j) {
    int id,n=c->n;
    memset(r,0,(size_t)n*sizeof(double));
    if(j)ks_limpiar_jacobiano(c,j);
    for(id=0;id<c->nc;id++) {
        Componente *m=&c->comp[id];
        ks_config *q=&m->cfg;
        if(q->tipo==KS_EXTERNO&&m->externo->contrato.no_lineal) {
            ModeloExterno *ext=m->externo;
            int row,col,local=ext->contrato.puertos+ext->contrato.internas;
            double *mem=ext->evaluacion,*valores,*res,*jl;
            if(!mem){if(ks_reservar((void**)&ext->evaluacion,&ext->cap_evaluacion,(size_t)local*local+2*(size_t)local,sizeof(double)))mem=NULL;else mem=ext->evaluacion;}
            if(!mem) {
                if(n)r[0]=NAN;
                ks_error(c,"Sin memoria en callback externo");
                return;
            }
            valores=mem;
            res=valores+local;
            jl=res+local;
            memset(res,0,(size_t)local*sizeof(double));
            if(j||!ext->propiedad)memset(jl,0,(size_t)local*local*sizeof(double));
            for(row=0;row<local;row++)valores[row]=ext->mapa[row]<0?0:z[ext->mapa[row]];
            ext->contrato.no_lineal(t,valores,res,ext->propiedad&&!j?NULL:jl,ext->contrato.contexto);
            for(row=0;row<local;row++) {
                if(ext->mapa[row]>=0)r[ext->mapa[row]]+=res[row];
                if(j)for(col=0;col<local;col++)poner(j,n,ext->mapa[row],ext->mapa[col],jl[row*local+col]);
            }

        }
        if(c->complementarios&&c->complementarios[id]) {
            /* §I.9 / §II.4.2: Fischer–Burmeister, respaldo semisuave.
             * a=i-Goff*v >=0; b=Vf*(1-Ron*Goff)-v+Ron*i >=0; a*b=0.
             * Escalas numéricas explícitas 1 A y 1 V, SI. No modifica z ni sigma. */
            int p=nodo(c,q->nodos[0]),d=nodo(c,q->nodos[1]);
            double v=(p<0?0:z[p])-(d<0?0:z[d]),i=z[m->rama];
            double aa=i-q->p[1]*v,bb=q->p[2]*(1-q->p[0]*q->p[1])-v+q->p[0]*i;
            double rho=hypot(aa,bb),den=rho+aa+bb;
            double f=(aa>=0&&bb>=0&&den>0)?-2*(aa/den)*bb:rho-aa-bb;
            double da=rho?aa/rho-1:sqrt(.5)-1,db=rho?bb/rho-1:sqrt(.5)-1;
            r[m->rama]+=f;
            if(j) {
                poner(j,n,m->rama,m->rama,da+q->p[0]*db);
                poner(j,n,m->rama,p,-q->p[1]*da-db);
                poner(j,n,m->rama,d,q->p[1]*da+db);
            }
        }
        if(q->tipo==KS_PARK||q->tipo==KS_INVERSA_PARK||q->tipo==KS_MODULADOR_TRIFASICO) {
            int idx=(int)q->p[0],l,ind[4];
            double v[4]= {
                0
            },salida=0,derivadas[4]= {
                0
            };
            for(l=0;l<4;l++) {
                ind[l]=q->entradas[l]<0?-1:c->comp[q->entradas[l]].salida;
                v[l]=ind[l]<0?0:z[ind[l]];
            }
            if(q->tipo==KS_PARK) {
                double ang=ind[3]<0?q->p[1]:v[3],co=cos(ang),si=sin(ang);
                if(idx==0) {
                    salida=co*v[0]+si*v[1];
                    derivadas[0]=co;
                    derivadas[1]=si;
                    derivadas[3]=-si*v[0]+co*v[1];
                }
                else if(idx==1) {
                    salida=-si*v[0]+co*v[1];
                    derivadas[0]=-si;
                    derivadas[1]=co;
                    derivadas[3]=-co*v[0]-si*v[1];
                }
                else {
                    salida=v[2];
                    derivadas[2]=1;
                }
            }
            else if(q->tipo==KS_INVERSA_PARK) {
                double ang=(ind[3]<0?q->p[1]:v[3])+(idx==1?-2:idx==2?2:0)*KS_PI_NUM/3,co=cos(ang),si=sin(ang);
                salida=co*v[0]-si*v[1]+v[2];
                derivadas[0]=co;
                derivadas[1]=-si;
                derivadas[2]=1;
                derivadas[3]=-si*v[0]-co*v[1];
            }
            else {
                /* §IV.9: max-min y derivada de la rama activa; empate estable por índice. */ int hi=0,lo=0;
                double bus=ind[3]<0?q->p[1]:v[3],span,den,centrado;
                for(l=1;l<3;l++) {
                    if(v[l]>v[hi])hi=l;
                    if(v[l]<v[lo])lo=l;
                }
                span=v[hi]-v[lo];
                /* A6 / §IV.9: saturación radial declarada; Vdc señal en entrada 3.
                 * Vdc=0: órdenes neutras; permite iniciar un bus descargado.
                 * Una señal Vdc negativa es inválida y se rechaza por Newton. */
                if(bus<0)salida=NAN;
                else if(bus==0)salida=.5;
                else {
                    den=MAXIMO(bus,span);
                    centrado=v[idx]-.5*(v[hi]+v[lo]);
                    salida=.5+centrado/den;
                    derivadas[idx]+=1/den;
                    derivadas[hi]-=.5/den;
                    derivadas[lo]-=.5/den;
                    if(span>bus) {
                        derivadas[hi]-=centrado/(den*den);
                        derivadas[lo]+=centrado/(den*den);
                    }
                    else derivadas[3]=-centrado/(den*den);
                }
            }
            r[m->salida]-=salida;
            if(j)for(l=0;l<4;l++)poner(j,n,m->salida,ind[l],-derivadas[l]);
        }
        if(q->tipo==KS_SHOCKLEY) {
            double d,vt=q->p[1]*q->p[2],ex=exponencial(z[m->estado]/vt,&d);
            /* §II.4.3: gmin sólo durante homotopía; la aceptación final usa 0. */
            r[m->estado]-=q->p[0]*(ex-1)+c->gmin_homotopia*z[m->estado];
            if(j)poner(j,n,m->estado,m->estado,-q->p[0]*d/vt-c->gmin_homotopia);
        }
        if(q->tipo==KS_PRODUCTO) {
            int a=q->entradas[0]<0?-1:c->comp[q->entradas[0]].salida,b=q->entradas[1]<0?-1:c->comp[q->entradas[1]].salida;
            double va=a<0?0:z[a],vb=b<0?0:z[b];
            r[m->salida]-=va*vb;
            if(j) {
                poner(j,n,m->salida,a,-vb);
                poner(j,n,m->salida,b,-va);
            }
        }
    }
}
