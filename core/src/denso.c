#include "interno.h"
/* §I.7–10: Hermite cúbica con z y derivadas consistentes en ambos extremos.
 * Las evaluaciones interiores no avanzan estados ni confirman modos.
 * Después se verifica la raíz sobre un único paso hasta el instante propuesto;
 * la secante sólo reintegra como corrección de fidelidad si resulta necesario. */
static double superficie_grupo(ks_circuito *c,const double *z,const int *ids,
                               const double *esc,int m,int *elegido) {
    double g=INFINITY;int j;
    for(j=0;j<m;j++) {
        double v=ks_superficie(c,ids[j],z)/esc[j];
        if(v<g){g=v;*elegido=ids[j];}
    }
    return g;
}
static int derivar(ks_circuito *c,double t,int lado,const double *z,double *d,
                   double *e,double *k,double *b,double *nr,double *jac,double *rhs,Lineal *lu) {
    int n=c->n,i,j;
    ks_estampar(c,t,lado,e,k,b);
    memset(nr,0,(size_t)n*sizeof(double));memset(jac,0,(size_t)n*n*sizeof(double));
    ks_no_lineal(c,t,z,nr,jac);
    for(i=0;i<n;i++) {
        rhs[i]=0;
        if(c->dinamica[i]) {
            rhs[i]=b[i]-nr[i];
            for(j=0;j<n;j++)rhs[i]-=k[(size_t)i*n+j]*z[j];
        }else for(j=0;j<n;j++)e[(size_t)i*n+j]=k[(size_t)i*n+j]+jac[(size_t)i*n+j];
    }
    for(i=0;i<c->nc;i++) {
        Componente *m=&c->comp[i];int tipo=m->cfg.tipo;
        double v=ks_onda_derivada(m,t,lado);
        if(m->externo&&m->externo->contrato.no_lineal&&m->externo->base_sensores<0)return -1;
        if(m->cfg.entradas[0]>=0)continue;
        if(tipo==KS_V||tipo==KS_VELOCIDAD)rhs[m->rama]=v;
        if(tipo==KS_CONSTANTE)rhs[m->salida]=v;
        if(tipo==KS_I||tipo==KS_PAR) {
            int a=c->nodos[m->cfg.nodos[0]].z,bn=c->nodos[m->cfg.nodos[1]].z;
            if(a>=0)rhs[a]-=v;
            if(bn>=0)rhs[bn]+=v;
        }
    }
    if(ks_factorizar(c,lu,e,n))return -1;
    ks_lu_densa.resolver(lu,rhs,n);memcpy(d,rhs,(size_t)n*sizeof(double));return 0;
}
static void interpolar(ks_circuito *c,double h,const double *z,const double *full,
                      const double *mid,const double *d0,const double *d1,double s,int metodo,double *q) {
    int i;double s2=s*s,s3=s2*s;
    for(i=0;i<c->n;i++) {
        if(metodo==2)q[i]=s<=.5?z[i]+2*s*(mid[i]-z[i]):mid[i]+(2*s-1)*(full[i]-mid[i]);
        else if(metodo)q[i]=z[i]+s*(full[i]-z[i]);
        else q[i]=(2*s3-3*s2+1)*z[i]+(s3-2*s2+s)*h*d0[i]+(-2*s3+3*s2)*full[i]+(s3-s2)*h*d1[i];
    }
}
/* Certificado del interpolante afín de una rama: si su derivada no es
 * positiva, el mínimo del grupo sólo puede cruzar una vez. Permite usar
 * anclas físicas originales en la secante sin seleccionar otra raíz. */
static int monotona(ks_circuito *c,int id,int metodo,double H,const double *z,const double *full,const double *mid,const double *d0,const double *d1) {
    Componente *m=&c->comp[id];int tipo=m->cfg.tipo,a,b;double y0,y1,v0,v1,A,B,C,maximo;
    if(tipo!=KS_DIODO&&tipo!=KS_SCR&&tipo!=KS_CANAL_IGBT)return 0;
    if(m->modo) {
        y0=z[m->rama]-m->cfg.p[1]*m->cfg.p[2];y1=full[m->rama]-m->cfg.p[1]*m->cfg.p[2];
        if(tipo==KS_CANAL_IGBT) {
            double u=ks_senal(c,m->cfg.entradas[0],z),u1=ks_senal(c,m->cfg.entradas[0],full);
            if(u!=u1||u-.5<=MAXIMO(y0,y1))return 0;
        }
        if(metodo==0){v0=d0[m->rama];v1=d1[m->rama];}else v0=v1=0;
    } else {
        if((tipo==KS_SCR||tipo==KS_CANAL_IGBT)&&ks_senal(c,m->cfg.entradas[0],z)<=.5)return 0;
        a=c->nodos[m->cfg.nodos[0]].z;b=c->nodos[m->cfg.nodos[1]].z;
        y0=m->cfg.p[2]-(a<0?0:z[a])+(b<0?0:z[b]);y1=m->cfg.p[2]-(a<0?0:full[a])+(b<0?0:full[b]);
        if(metodo==0){v0=-(a<0?0:d0[a])+(b<0?0:d0[b]);v1=-(a<0?0:d1[a])+(b<0?0:d1[b]);}else v0=v1=0;
    }
    if(y1>=y0)return 0;
    if(metodo==1)return 1;
    if(metodo==2){double ym=ks_superficie(c,id,mid);return y0>=ym&&ym>=y1;}
    A=2*y0-2*y1+H*(v0+v1);B=-3*y0+3*y1-H*(2*v0+v1);C=H*v0;
    maximo=MAXIMO(C,3*A+2*B+C);
    if(A<0){double x=-B/(3*A);if(x>0&&x<1)maximo=MAXIMO(maximo,3*A*x*x+2*B*x+C);}
    return maximo<=0;
}
int ks_localizar_denso(ks_circuito *c,double t,const double *z,double *fin,
                       int metodo,int *temporal,double *cand,double *tmp,
                       int *activar,int *evento) {
    int i,j,m=0,n=c->n,id=-1,it=0,rc=0,mono=1,*ids=c->w_denso.indices,dm=metodo;
    double H=*fin-t,lo=0,hi=H,fl=0,fh=0,tau=H,anterior=0,ga=0;
    double *mem=c->w_denso.datos,*full,*mid,*d0,*d1,*q,*esc,*g0,*g1,*prev,*e,*k,*b,*nr,*jac,*rhs;
    size_t n2=(size_t)n*n;
    *evento=-1;memset(activar,0,(size_t)c->nc*sizeof(int));
    if(!c->nsuperficies)return 0;
    if(!mem||!ids)return ks_error(c,"Sin espacio de localización");
    full=mem;mid=full+n;d0=mid+n;d1=d0+n;q=d1+n;b=q+n;nr=b+n;rhs=nr+n;
    esc=rhs+n;g0=esc+c->nc;g1=g0+c->nc;prev=g1+c->nc;e=prev+c->nc;k=e+n2;jac=k+n2;
    memcpy(full,cand,(size_t)n*sizeof(double));memcpy(mid,tmp,(size_t)n*sizeof(double));
    for(i=0;i<c->nsuperficies;i++) {
        int x=c->superficies[i];
        g0[x]=ks_superficie(c,x,z);g1[x]=ks_superficie(c,x,full);prev[x]=g0[x];
        if(g0[x]>=-1e-10&&g1[x]<-1e-10)m++;
        if(c->comp[x].externo&&c->comp[x].externo->eventos_angulares) {
            int ang=c->comp[x].estado+c->comp[x].externo->base_sensores+2;
            if(fabs(full[ang]-z[ang])>KS_PI_NUM/12*(1+1e-12)){rc=2;id=x;goto fin;}
        }
    }
    if(!m&&!c->curva_control) {
        /* El reinicio aporta un punto físico interior. Diagnosticar la
         * violación sin confirmar una raíz ni subdividir indefinidamente
         * la cancelación algebraica cercana a cero (§I.10). */
        if(metodo==2)for(i=0;i<c->nsuperficies;i++) {
            int x=c->superficies[i];if(g0[x]>=-1e-10&&ks_superficie(c,x,mid)<-1e-10){
                if(!(c->aviso_interior&1)){if(ks_anotar(c,x,0,0,5))return -1;c->reg[c->nreg-1].paso=H;c->reg[c->nreg-1].error=ks_superficie(c,x,mid);c->aviso_interior|=1;}
                return 0;
            }
        }
        /* La ruta económica no certifica ausencia de pares de raíces entre
         * extremos del mismo signo. Advertirlo explícitamente. */
        if(!(c->aviso_interior&4)){if(ks_anotar(c,-1,0,0,8))return -1;c->reg[c->nreg-1].paso=H;c->aviso_interior|=4;}
        return 0;
    }
    if(metodo==0&&(derivar(c,t,1,z,d0,e,k,b,nr,jac,rhs,&c->w_denso.lu)||
       derivar(c,*fin,*temporal?-1:1,full,d1,e,k,b,nr,jac,rhs,&c->w_denso.lu))) {
        dm=1;
        if(!(c->aviso_interior&2)){if(ks_anotar(c,-1,0,0,7))return -1;c->reg[c->nreg-1].paso=H;c->aviso_interior|=2;}
    }
    mono=m>0;
    for(i=0;i<c->nsuperficies;i++) {
        int x=c->superficies[i];
        if(g0[x]>=-1e-10&&g1[x]<-1e-10&&!monotona(c,x,dm,H,z,full,mid,d0,d1))mono=0;
    }
    /* §I.10 / revisión I1: aislar el PRIMER subintervalo entre todas las
     * superficies. Illinois jamás recibe de nuevo el paso completo. */
    m=0;
    for(it=1;it<=8;it++) {
        double s=(double)it/8;
        interpolar(c,H,z,full,mid,d0,d1,s,dm,q);
        if(c->hay_seno)ks_fuentes_densas(c,t+s*H,(*temporal&&it==8)?-1:1,q);
        for(i=0;i<c->nsuperficies;i++) {
            int x=c->superficies[i];double v=ks_superficie(c,x,q);
            if(prev[x]>=-1e-10&&v<-1e-10)ids[m++]=x;
            prev[x]=v;
        }
        if(m){lo=H*(it-1)/8;hi=H*s;break;}
    }
    if(!m)return 0;
    for(j=0;j<m;j++)if(!(g0[ids[j]]>=-1e-10&&g1[ids[j]]<-1e-10))mono=0;
    if(mono){m=0;for(i=0;i<c->nsuperficies;i++){int x=c->superficies[i];if(g0[x]>=-1e-10&&g1[x]<-1e-10)ids[m++]=x;}}
    for(j=0;j<m;j++) {
        int x=ids[j];id=x;
        if(g1[x]>=-1e-10){rc=2;goto fin;} /* cruce par interior: subdividir */
        esc[j]=MAXIMO(MAXIMO(fabs(g0[x]),fabs(g1[x])),DBL_MIN);
    }
    interpolar(c,H,z,full,mid,d0,d1,lo/H,dm,q);
    if(c->hay_seno)ks_fuentes_densas(c,t+lo,1,q);
    fl=superficie_grupo(c,q,ids,esc,m,&id);
    interpolar(c,H,z,full,mid,d0,d1,hi/H,dm,q);
    if(c->hay_seno)ks_fuentes_densas(c,t+hi,(*temporal&&hi==H)?-1:1,q);
    fh=superficie_grupo(c,q,ids,esc,m,&id);
    {
        double a=lo,beta=hi,fa=fl,fb=fh;
        if(fa<=0)tau=MINIMO(beta,a+1e-13);
        else for(it=0;it<60;it++) {
            double g;tau=(a*fb-beta*fa)/(fb-fa);
            if(!(tau>a&&tau<beta))tau=.5*(a+beta);
            interpolar(c,H,z,full,mid,d0,d1,tau/H,dm,q);
            if(c->hay_seno)ks_fuentes_densas(c,t+tau,1,q);
            g=superficie_grupo(c,q,ids,esc,m,&id);
            if(fabs(g)<1e-11||beta-a<=MINIMO(c->op.tolerancia_evento,1e-13))break;
            if(g<0){beta=tau;fb=g;fa*=.5;}else{a=tau;fa=g;fb*=.5;}
        }
    }
    double aislado_lo=lo,aislado_hi=hi;
    lo=0;hi=H;fl=superficie_grupo(c,z,ids,esc,m,&id);fh=superficie_grupo(c,full,ids,esc,m,&id);
    anterior=H;ga=fh;
    for(it=0;it<50;it++) {
        double g,siguiente,extremo=t+tau,error_t=INFINITY;
        int lado=(*temporal&&H-tau<=c->op.tolerancia_evento)?-1:1;
        if(lado<0){tau=H;extremo=*fin;}
        if(extremo<=t)extremo=nextafter(t,INFINITY);
        if(metodo==2) {
            double mitad=t+(extremo-t)/2;
            if(ks_paso(c,t,z,mitad,1,1,q)||ks_paso(c,mitad,q,extremo,1,lado,cand)){rc=2;goto fin;}
        }else if(ks_paso(c,t,z,extremo,metodo,lado,cand)){rc=2;goto fin;}
        g=superficie_grupo(c,cand,ids,esc,m,&id);
        for(j=0;j<m;j++)if(ids[j]==id) {
            double pendiente=(g1[id]-g0[id])/(H*esc[j]);if(pendiente<0)error_t=fabs(g/pendiente);
        }
        if(g<0&&(fabs(g)<1e-10||error_t<=MINIMO(c->op.tolerancia_evento,1e-13)||hi-lo<=MINIMO(c->op.tolerancia_evento,1e-13)))break;
        if(g<0){hi=tau;fh=g;}else{lo=tau;fl=g;}
        siguiente=it<10?tau-g*(tau-anterior)/(g-ga):.5*(lo+hi);
        if(!(siguiente>lo&&siguiente<hi))siguiente=(lo*fh-hi*fl)/(fh-fl);
        if(!(siguiente>lo&&siguiente<hi))siguiente=.5*(lo+hi);
        if(g>=0&&siguiente-tau<MINIMO(c->op.tolerancia_evento,1e-13))siguiente=MINIMO(hi,tau+MINIMO(c->op.tolerancia_evento,1e-13));
        if(!mono&&(siguiente<aislado_lo||siguiente>aislado_hi)){
            double a=MAXIMO(lo,aislado_lo),b=MINIMO(hi,aislado_hi);
            if(!(b>a)){rc=2;goto fin;}siguiente=.5*(a+b);
        }
        anterior=tau;ga=g;tau=siguiente;
    }
    if(it==50){rc=2;goto fin;}
    for(j=0;j<m;j++) {
        int x=ids[j];double g=ks_superficie(c,x,cand),pendiente=(g1[x]-g0[x])/H;
        if(x==id||(pendiente<0&&fabs(g/pendiente)<=c->op.tolerancia_evento))activar[x]=1;
    }
    *evento=id;
    if(!(*temporal&&H-tau<=c->op.tolerancia_evento)){*fin=t+tau;*temporal=0;}
fin:
#ifdef KS_DEBUG_RAIZ
    if(rc&&H<1e-9)fprintf(stderr,"raiz rc=%d t=%.17g h=%.12g id=%d g0=%.12g g1=%.12g m=%d it=%d lo=%.12g hi=%.12g\n",rc,t,H,id,id<0?0:g0[id],id<0?0:g1[id],m,it,lo,hi);
#endif
    if(rc){memcpy(cand,full,(size_t)n*sizeof(double));memcpy(tmp,mid,(size_t)n*sizeof(double));*evento=id;}
    return rc;
}
