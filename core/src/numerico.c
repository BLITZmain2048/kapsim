#include "interno.h"
static int no_lineal(const ks_circuito *c) {
    int i;
    for(i=0;i<c->nc;i++)if(c->comp[i].cfg.tipo==KS_SHOCKLEY||c->comp[i].cfg.tipo==KS_PRODUCTO||(c->comp[i].cfg.tipo>=KS_PARK&&c->comp[i].cfg.tipo<=KS_MODULADOR_TRIFASICO)||(c->comp[i].externo&&c->comp[i].externo->contrato.no_lineal))return 1;
    return 0;
}
static uint64_t firma(const ks_circuito *c) {
    uint64_t h=1469598103934665603ULL;
    int i;
    for(i=0;i<c->nc;i++) {
        h^=(uint64_t)(c->comp[i].modo+2);
        h*=1099511628211ULL;
    }
    return h;
}
static int diagnostico(ks_circuito *c,const char *causa) {
    size_t len;
    int i;
    ks_error(c,"%s en t=%.17g. Componentes:",causa,c->t);
    len=strlen(c->error);
    for(i=0;i<c->nc&&len+KS_NOMBRE+2<sizeof(c->error);i++)len+=(size_t)snprintf(c->error+len,sizeof(c->error)-len," %s",c->comp[i].nombre);
    return -1;
}
/* §I.6 y §III.12: F=0, estados impuestos y derivadas de restricciones
 * algebraicas. Sólo se permiten derivadas libres, nunca potenciales libres.
 * La diferenciación de KCL permite el tercer modo DCM con iL=0, vL=0. */
int ks_consistente(ks_circuito *c,double t,int lado,double *z) {
    int n=c->n,nn=2*n,i,j,row,it,nl=no_lineal(c),rc=-1;
    size_t n2=(size_t)n*n;
    double *buf=(double*)calloc(6*n2+12*(size_t)n,sizeof(double)),*a=(double*)calloc((size_t)nn*nn,sizeof(double)),*rhs=(double*)malloc((size_t)nn*sizeof(double));
    double *e,*k,*jac,*b,*nr,*der,*hold,*zn;
    if(!buf||!a||!rhs) {
        free(buf);
        free(a);
        free(rhs);
        return ks_error(c,"Sin memoria en inicialización");
    }
    e=buf;
    k=e+n2;
    jac=k+n2;
    b=jac+n2;
    nr=b+n;
    der=nr+n;
    hold=der+n;
    zn=hold+n;
    memcpy(hold,z,(size_t)n*sizeof(double));
    ks_estampar(c,t,lado,e,k,b);
    for(i=0;i<c->nc;i++) {
        Componente *m=&c->comp[i];
        int tipo=m->cfg.tipo,pa=m->cfg.nodos[0],pb=m->cfg.nodos[1];
        double v=ks_onda_derivada(m,t,lado);
        if(m->cfg.entradas[0]>=0)continue;
        if(tipo==KS_V||tipo==KS_VELOCIDAD)der[m->rama]=v;
        if(tipo==KS_CONSTANTE)der[m->salida]=v;
        if(tipo==KS_I||tipo==KS_PAR) {
            if(c->nodos[pa].z>=0)der[c->nodos[pa].z]-=v;
            if(c->nodos[pb].z>=0)der[c->nodos[pb].z]+=v;
        }
    }
    for(it=0;it<(nl?100:1);it++) {
        memset(a,0,(size_t)nn*nn*sizeof(double));
        memset(rhs,0,(size_t)nn*sizeof(double));
        memset(nr,0,(size_t)n*sizeof(double));
        memset(jac,0,n2*sizeof(double));
        ks_no_lineal(c,t,z,nr,jac);
        {
            int invalido=0;
            for(i=0;i<n;i++)if(!isfinite(nr[i]))invalido=1;
            for(i=0;i<n*n;i++)if(!isfinite(jac[i]))invalido=1;
            if(invalido) {
                rc=-4;
                break;
            }
        }
        for(i=0;i<n;i++) {
            rhs[i]=b[i]-nr[i];
            for(j=0;j<n;j++) {
                a[i*nn+j]=k[i*n+j]+jac[i*n+j];
                a[i*nn+n+j]=e[i*n+j];
                rhs[i]+=jac[i*n+j]*z[j];
            }
        }
        row=n;
        for(i=0;i<n;i++)if(c->dinamica[i]) {
            a[row*nn+i]=1;
            rhs[row++]=hold[i];
        }
        for(i=0;i<n;i++)if(!c->dinamica[i]) {
            for(j=0;j<n;j++)a[row*nn+n+j]=k[i*n+j]+jac[i*n+j];
            rhs[row++]=der[i];
        }
        rc=ks_resolver_rango(a,rhs,nn,n,1e-13);
        if(rc)break;
        for(i=0;i<n;i++)if(!isfinite(rhs[i]))rc=-4;
        if(rc)break;
        memcpy(zn,rhs,(size_t)n*sizeof(double));
        if(!nl) {
            memcpy(z,zn,(size_t)n*sizeof(double));
            break;
        }
        {
            double change=0,alpha=1;
            for(i=0;i<c->nc;i++)if(c->comp[i].cfg.tipo==KS_SHOCKLEY) {
                j=c->comp[i].estado;
                if(zn[j]-z[j]>.15)alpha=MINIMO(alpha,.15/(zn[j]-z[j]));
            }
            for(i=0;i<n;i++) {
                double dz=alpha*(zn[i]-z[i]);
                change=MAXIMO(change,fabs(dz)/(1+fabs(z[i])));
                z[i]+=dz;
            }
            c->estad.iteraciones_newton++;
            if(change<1e-11)break;
        }
    }
    if(nl&&it==100)rc=-4;
    free(buf);
    free(a);
    free(rhs);
    return rc?diagnostico(c,"Inicialización/reinicio inconsistente: isla, corte L/I, lazo ideal o Newton sin convergencia"):0;
}
static double residual(ks_circuito *c,double t,const double *a,const double *rhs,const double *z,double *r,double *jac) {
    int i,j,n=c->n;
    double norm=0;
    memset(r,0,(size_t)n*sizeof(double));
    if(jac)memset(jac,0,(size_t)n*n*sizeof(double));
    ks_no_lineal(c,t,z,r,jac);
    for(i=0;i<n;i++) {
        double esc=MAXIMO(1e-3,fabs(rhs[i]));
        for(j=0;j<n;j++) {
            r[i]+=a[i*n+j]*z[j];
            esc+=fabs(a[i*n+j])*MAXIMO(1e-3,fabs(z[j]));
        }
        r[i]-=rhs[i];
        if(!isfinite(r[i])||!isfinite(esc))return INFINITY;
        norm=MAXIMO(norm,fabs(r[i])/esc);
    }
    return norm;
}
/* §I.7–I.9: trapezoidal sólo en filas diferenciales; restricciones en t1
 * se resuelven directamente. Todo historial proviene del estado confirmado. */
int ks_paso(ks_circuito *c,double t,const double *z,double fin,int metodo,int lado,double *out) {
    int n=c->n,i,j,it,rc=0,nl=no_lineal(c);
    size_t n2=(size_t)n*n;
    double h=fin-t;
    double alpha=(metodo?1:2)/h;
    double *buf=(double*)calloc(5*n2+10*(size_t)n,sizeof(double));
    double *e,*k,*a,*jac,*b,*b0,*rhs,*nr,*r,*delta,*trial,*rt;
    Lineal local= {
        0
    };
    if(!buf)return ks_error(c,"Sin memoria en paso");
    e=buf;
    k=e+n2;
    a=k+n2;
    jac=a+n2;
    b=jac+n2;
    b0=b+n;
    rhs=b0+n;
    nr=rhs+n;
    r=nr+n;
    delta=r+n;
    trial=delta+n;
    rt=trial+n;
    ks_estampar(c,t,1,e,k,b0);
    ks_no_lineal(c,t,z,nr,NULL);
    ks_estampar(c,fin,lado,e,k,b);
    for(i=0;i<n;i++) {
        rhs[i]=b[i];
        for(j=0;j<n;j++) {
            a[i*n+j]=alpha*e[i*n+j]+k[i*n+j];
            if(c->dinamica[i])rhs[i]+=alpha*e[i*n+j]*z[j]-(metodo?0:k[i*n+j]*z[j]);
        }
        if(c->dinamica[i]&&!metodo)rhs[i]+=b0[i]-nr[i];
    }
    if(!nl) {
        Cache *ca=NULL;
        uint64_t key=firma(c);
        for(i=0;i<c->ncache;i++)if(c->cache[i].valido&&c->cache[i].clave==key&&c->cache[i].h==h&&c->cache[i].metodo==metodo) {
            int igual=1,l;
            for(l=0;l<c->nc;l++)if(c->cache[i].modos[l]!=c->comp[l].modo)igual=0;
            if(!igual)continue;
            ca=&c->cache[i];
            c->estad.aciertos_cache++;
            break;
        }
        if(!ca) {
            if(c->ncache) {
                int lru=0;
                for(i=0;i<c->ncache;i++)if(!c->cache[i].valido) {
                    lru=i;
                    break;
                }
                else if(c->cache[i].uso<c->cache[lru].uso)lru=i;
                ca=&c->cache[lru];
                ca->clave=key;
                ca->h=h;
                ca->metodo=metodo;
                ca->valido=0;
                for(i=0;i<c->nc;i++)ca->modos[i]=c->comp[i].modo;
                if(ks_lu_densa.factorizar(&ca->sistema,a,n))rc=-1;
                else ca->valido=1;
            }
            else if(ks_lu_densa.factorizar(&local,a,n))rc=-1;
            c->estad.factorizaciones++;
        }
        if(!rc) {
            memcpy(out,rhs,(size_t)n*sizeof(double));
            ks_lu_densa.resolver(ca?&ca->sistema:&local,out,n);
            if(ca)ca->uso=++c->uso;
        }
    }
    else {
        memcpy(out,z,(size_t)n*sizeof(double));
        for(it=0;it<100;it++) {
            double norm=residual(c,fin,a,rhs,out,r,jac),lambda=1;
#ifdef KS_DEPURAR_NEWTON
            if(it<3||it==10||it==99)fprintf(stderr,"Newton t=%.9g fin=%.9g iter=%d norma=%.9g\n",t,fin,it,norm);
#endif
            c->estad.iteraciones_newton++;
            if(norm<1e-11)break;
            for(i=0;i<n;i++) {
                delta[i]=-r[i];
                for(j=0;j<n;j++)jac[i*n+j]+=a[i*n+j];
            }
            if(ks_lu_densa.factorizar(&local,jac,n)) {
                rc=-1;
                break;
            }
            c->estad.factorizaciones++;
            ks_lu_densa.resolver(&local,delta,n);
            do {
                for(i=0;i<n;i++)trial[i]=out[i]+lambda*delta[i];
                if(ks_proyectar_medidas(c,trial)) {
                    rc=-1;
                    break;
                }
                if(residual(c,fin,a,rhs,trial,rt,NULL)<norm*(1-1e-4*lambda))break;
                lambda*=.5;
            }
            while(lambda>1e-8);
            if(lambda<=1e-8) {
                rc=-1;
                break;
            }
            memcpy(out,trial,(size_t)n*sizeof(double));
        }
        if(it==100)rc=-1;
    }
    for(i=0;i<n;i++)if(!isfinite(out[i]))rc=-1;
    ks_lu_densa.liberar(&local);
    free(buf);
    return rc;
}
