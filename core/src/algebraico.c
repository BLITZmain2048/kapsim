#include "interno.h"
/* §I.6, §I.9–I.10 y §III.12: estados diferenciales fijos en cada cara.
 * La LU algebraica se conserva por modo como precondicionador de Newton.
 * El residual y su escala se vuelven a evaluar con el jacobiano verdadero;
 * convergencia lenta o búsqueda fallida obligan a refrescar la matriz. */
static double norma(ks_circuito *c,double t,const double *k,const double *b,
                    const double *z,double *r,double *jac,int actualizar) {
    ks_no_lineal(c,t,z,r,actualizar?jac:NULL);
    return ks_norma_algebraica(c,k,b,z,r,jac);
}
int ks_algebraico(ks_circuito *c,double t,int lado,double *z) {
    int nl=ks_es_no_lineal(c),n=c->n,m=0,i,j,it,rc=-1,disponible=0,*indices=c->w_alg.indices;
    size_t n2=(size_t)n*n;
    double *mem=c->w_alg.datos,*e,*k,*jac,*a,*b,*r,*rhs,*hold,*trial,*rt;
    double anterior=INFINITY;
    uint64_t clave=1469598103934665603ULL;
    Cache *ca=NULL;Lineal *lu=&c->w_alg.lu;
    if(!mem||!indices)return -1;
    e=mem;k=e+n2;jac=k+n2;a=jac+n2;b=a+n2;r=b+n;
    rhs=r+n;hold=rhs+n;trial=hold+n;rt=trial+n;
    memcpy(hold,z,(size_t)n*sizeof(double));
    for(i=0;i<n;i++)if(!c->dinamica[i])indices[m++]=i;
    ks_estampar(c,t,lado,e,k,b);
    for(i=0;i<c->nc;i++){clave^=(uint64_t)((nl?c->comp[i].modo:ks_modo_matriz(&c->comp[i]))+2);clave*=1099511628211ULL;}
    for(i=0;i<c->ncache&&!(nl&&c->newton_sin_reuso);i++)if(c->cache[i].valido&&c->cache[i].metodo==2&&c->cache[i].clave==clave) {
        int igual=1;
        for(j=0;j<c->nc;j++)if(c->cache[i].modos[j]!=(nl?c->comp[j].modo:ks_modo_matriz(&c->comp[j])))igual=0;
        if(igual){ca=&c->cache[i];lu=&ca->sistema;disponible=1;break;}
    }
    /* §I.4–I.6: en cada modo lineal basta una solución, sin Newton.
     * La misma LRU conserva Kaa; los estados diferenciales siguen fijos. */
    if(!nl) {
        if(!disponible) {
            if(c->ncache) {
                int lru=0;
                for(i=0;i<c->ncache;i++)if(!c->cache[i].valido){lru=i;break;}
                else if(c->cache[i].uso<c->cache[lru].uso)lru=i;
                ca=&c->cache[lru];lu=&ca->sistema;ca->valido=0;
            }
            for(i=0;i<m;i++)for(j=0;j<m;j++)a[(size_t)i*m+j]=k[(size_t)indices[i]*n+indices[j]];
            if(ks_factorizar(c,lu,a,m))return -2;
            if(ca){ca->clave=clave;ca->h=0;ca->metodo=2;ca->valido=1;for(i=0;i<c->nc;i++)ca->modos[i]=ks_modo_matriz(&c->comp[i]);}
        }else c->estad.aciertos_cache++;
        for(i=0;i<m;i++) {
            int row=indices[i];rhs[i]=b[row];
            for(j=0;j<n;j++)if(c->dinamica[j])rhs[i]-=k[(size_t)row*n+j]*z[j];
        }
        ks_lu_densa.resolver(lu,rhs,m);if(ca)ca->uso=++c->uso;
        for(i=0;i<m;i++)z[indices[i]]=rhs[i];
        memset(r,0,(size_t)n*sizeof(double));
        if(!ks_proyectar_medidas(c,z)&&ks_norma_algebraica(c,k,b,z,r,NULL)<1e-11)return 0;
        memcpy(z,hold,(size_t)n*sizeof(double));if(ca)ca->valido=0;return -1;
    }
    for(it=0;it<(c->en_homotopia?c->newton_limites[3]:c->newton_limites[1]);it++) {
        double error=norma(c,t,k,b,z,r,jac,1),lambda=1;
        int refrescar=c->newton_sin_reuso||!disponible||(isfinite(anterior)&&error>.3*anterior);
        c->estad.iteraciones_newton++;
        if(error<1e-11){c->ultimo_residuo=error;rc=0;break;}
        if(refrescar) {
            if(!ca&&c->ncache&&!c->newton_sin_reuso) {
                int lru=0;
                for(i=0;i<c->ncache;i++)if(!c->cache[i].valido){lru=i;break;}
                else if(c->cache[i].uso<c->cache[lru].uso)lru=i;
                ca=&c->cache[lru];lu=&ca->sistema;
            }
            if(ca)ca->valido=0;
            for(i=0;i<m;i++) {
                int row=indices[i];
                for(j=0;j<m;j++)a[(size_t)i*m+j]=k[(size_t)row*n+indices[j]]+jac[(size_t)row*n+indices[j]];
            }
            c->rendimiento[5]++;
            if(ks_factorizar(c,lu,a,m))break;
            disponible=1;
            if(ca) {
                ca->clave=clave;ca->h=0;ca->metodo=2;ca->valido=1;
                for(i=0;i<c->nc;i++)ca->modos[i]=c->comp[i].modo;
            }
        }else {if(ca)c->estad.aciertos_cache++;else c->reusos_newton++;}
        for(i=0;i<m;i++)rhs[i]=-r[indices[i]];
        ks_lu_densa.resolver(lu,rhs,m);
        if(ca)ca->uso=++c->uso;
        memset(trial,0,(size_t)n*sizeof(double));
        for(i=0;i<m;i++)trial[indices[i]]=rhs[i];
        lambda=ks_amortiguar_union(c,z,trial);
        do {
            memcpy(trial,z,(size_t)n*sizeof(double));
            for(i=0;i<m;i++)trial[indices[i]]+=lambda*rhs[i];
            if(ks_proyectar_medidas(c,trial)){lambda=0;break;}
            if(norma(c,t,k,b,trial,rt,jac,0)<error*(1-1e-4*lambda))break;
            lambda*=.5;
        }while(lambda>1e-8);
        if(lambda<=1e-8) {
            if(!refrescar){disponible=0;anterior=INFINITY;continue;}
            break;
        }
        memcpy(z,trial,(size_t)n*sizeof(double));anterior=error;
    }
    if(rc){memcpy(z,hold,(size_t)n*sizeof(double));if(ca)ca->valido=0;}
    return rc;
}
