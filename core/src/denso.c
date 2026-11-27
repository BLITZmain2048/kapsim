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
int ks_localizar_denso(ks_circuito *c,double t,const double *z,double *fin,
                       int metodo,int *temporal,double *cand,double *tmp,
                       int *activar,int *evento) {
    int i,j,m=0,n=c->n,id=-1,it,rc=1,*ids;
    double H=*fin-t,lo=0,hi=H,fl=INFINITY,fh=INFINITY,tau=H,anterior=0,ga=0;
    double *mem,*full,*mid,*d0,*d1,*q,*esc,*g0,*g1,*e,*k,*b,*nr,*jac,*rhs;
    size_t n2=(size_t)n*n;
    Lineal *lu=&c->w_denso.lu;
    for(i=0;i<c->nc;i++) {
        activar[i]=0;
        if(ks_superficie(c,i,z)>=-1e-10&&ks_superficie(c,i,cand)<-1e-10)m++;
    }
    if(!m){*evento=-1;return 0;}
    mem=c->w_denso.datos;ids=c->w_denso.indices;
    if(!mem||!ids)return 1;
    full=mem;mid=full+n;d0=mid+n;d1=d0+n;q=d1+n;
    b=q+n;nr=b+n;rhs=nr+n;esc=rhs+n;g0=esc+m;g1=g0+m;
    e=g1+m;k=e+n2;jac=k+n2;
    memcpy(full,cand,(size_t)n*sizeof(double));memcpy(mid,tmp,(size_t)n*sizeof(double));
    for(i=0,j=0;i<c->nc;i++) {
        double a=ks_superficie(c,i,z),v=ks_superficie(c,i,cand);
        if(a>=-1e-10&&v< -1e-10) {
            ids[j]=i;g0[j]=a;g1[j]=v;esc[j]=MAXIMO(MAXIMO(fabs(a),fabs(v)),DBL_MIN);
            fl=MINIMO(fl,a/esc[j]);fh=MINIMO(fh,v/esc[j]);j++;
        }
    }
    if(metodo==0) {
        if(derivar(c,t,1,z,d0,e,k,b,nr,jac,rhs,lu)||derivar(c,*fin,(*temporal?-1:1),full,d1,e,k,b,nr,jac,rhs,lu))goto fin;
    }
    if(fl<=0)tau=MINIMO(H,1e-13);
    else for(it=0;it<60;it++) {
        double g;
        tau=(lo*fh-hi*fl)/(fh-fl);
        if(!(tau>lo&&tau<hi))tau=.5*(lo+hi);
        interpolar(c,H,z,full,mid,d0,d1,tau/H,metodo,q);
        g=superficie_grupo(c,q,ids,esc,m,&id);
        if(fabs(g)<1e-11||hi-lo<=MINIMO(c->op.tolerancia_evento,1e-13))break;
        if(g<0){hi=tau;fh=g;fl*=.5;}else{lo=tau;fl=g;fh*=.5;}
    }
    /* Comprobación exacta y corrección secante: la interpolación jamás se
     * confirma como estado. Se mide cada reintegración en llamadas_paso. */
    lo=0;hi=H;fl=superficie_grupo(c,z,ids,esc,m,&id);
    fh=superficie_grupo(c,full,ids,esc,m,&id);anterior=H;ga=fh;
    for(it=0;it<10;it++) {
        double g,siguiente,extremo=t+tau;
        int lado=(*temporal&&H-tau<=c->op.tolerancia_evento)?-1:1;
        if(lado<0){tau=H;extremo=*fin;}
        if(extremo<=t)extremo=nextafter(t,INFINITY);
        if(metodo==2) {
            double mitad=t+(extremo-t)/2;
            if(ks_paso(c,t,z,mitad,1,1,q)||ks_paso(c,mitad,q,extremo,1,lado,cand))goto fin;
        }else if(ks_paso(c,t,z,extremo,metodo,lado,cand))goto fin;
        g=superficie_grupo(c,cand,ids,esc,m,&id);
        /* Se confirma la cara negativa, como en la bisección original. Un
         * residual positivo diminuto no basta: Newton puede conservar z en
         * un subpaso de una ULP y producir un evento sin avance físico. */
        /* §I.10: estimar también el error temporal del residual físico.
         * Se conserva la cota temporal estricta anterior y la cara negativa.
         * No se confirma la interpolación ni se omite el paso hasta el evento. */
        double error_t=INFINITY;
        for(j=0;j<m;j++)if(ids[j]==id) {
            double pendiente=(g1[j]-g0[j])/(H*esc[j]);
            if(pendiente<0)error_t=fabs(g/pendiente);
        }
        if(g<0&&(fabs(g)<1e-10||error_t<=MINIMO(c->op.tolerancia_evento,1e-13)||hi-lo<=MINIMO(c->op.tolerancia_evento,1e-13))) {rc=0;break;}
        if(g<0){hi=tau;fh=g;}else{lo=tau;fl=g;}
        siguiente=tau-g*(tau-anterior)/(g-ga);
        if(!(siguiente>lo&&siguiente<hi))siguiente=(lo*fh-hi*fl)/(fh-fl);
        if(!(siguiente>lo&&siguiente<hi))siguiente=.5*(lo+hi);
        if(g>=0&&siguiente-tau<MINIMO(c->op.tolerancia_evento,1e-13))
            siguiente=MINIMO(hi,tau+MINIMO(c->op.tolerancia_evento,1e-13));
        anterior=tau;ga=g;tau=siguiente;
    }
    if(rc)goto fin;
    for(j=0;j<m;j++) {
        double g=ks_superficie(c,ids[j],cand),pendiente=(g1[j]-g0[j])/H;
        if(ids[j]==id||(pendiente<0&&fabs(g/pendiente)<=c->op.tolerancia_evento))activar[ids[j]]=1;
    }
    *evento=id;
    if(!(*temporal&&H-tau<=c->op.tolerancia_evento)){*fin=t+tau;*temporal=0;}
    fin:
    if(rc){memcpy(cand,full,(size_t)n*sizeof(double));memcpy(tmp,mid,(size_t)n*sizeof(double));}
    return rc; /* El circuito conserva el espacio y sus factores. */
}
