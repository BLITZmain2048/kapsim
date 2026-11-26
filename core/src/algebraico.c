#include "interno.h"
/* §I.6, §I.10 y §III.12: después de un evento no se buscan otra vez estados
 * ni derivadas. Se resuelven G(z)=0 con las variables diferenciales fijas.
 * Un sistema algebraico singular vuelve a la inicialización completa; nunca
 * se regulariza ni se permite cambiar un estado físico para cerrar un corte. */
static double norma(ks_circuito *c,double t,const double *k,const double *b,
                    const double *z,double *r,double *jac) {
    ks_no_lineal(c,t,z,r,jac);
    return ks_norma_algebraica(c,k,b,z,r,jac);
}
int ks_algebraico(ks_circuito *c,double t,int lado,double *z) {
    int n=c->n,m=0,i,j,it,rc=-1,*indices=c->w_alg.indices;
    size_t n2=(size_t)n*n;
    double *mem=c->w_alg.datos;
    double *e,*k,*jac,*a,*b,*r,*rhs,*hold,*trial,*rt;
    Lineal *lu=&c->w_alg.lu;
    if(!mem||!indices)return -1;
    e=mem;k=e+n2;jac=k+n2;a=jac+n2;b=a+n2;r=b+n;
    rhs=r+n;hold=rhs+n;trial=hold+n;rt=trial+n;
    memcpy(hold,z,(size_t)n*sizeof(double));
    for(i=0;i<n;i++)if(!c->dinamica[i])indices[m++]=i;
    ks_estampar(c,t,lado,e,k,b);
    for(it=0;it<30;it++) {
        double error=norma(c,t,k,b,z,r,jac),lambda=1;
        c->estad.iteraciones_newton++;
        if(error<1e-11){rc=0;break;}
        for(i=0;i<m;i++) {
            int row=indices[i];rhs[i]=-r[row];
            for(j=0;j<m;j++)a[(size_t)i*m+j]=k[(size_t)row*n+indices[j]]+jac[(size_t)row*n+indices[j]];
        }
        if(ks_factorizar(c,lu,a,m))break;
        ks_lu_densa.resolver(lu,rhs,m);
        for(i=0;i<c->nc;i++)if(c->comp[i].cfg.tipo==KS_SHOCKLEY) {
            int estado=c->comp[i].estado;
            for(j=0;j<m;j++)if(indices[j]==estado&&rhs[j]>.15)lambda=MINIMO(lambda,.15/rhs[j]);
        }
        do {
            memcpy(trial,z,(size_t)n*sizeof(double));
            for(i=0;i<m;i++)trial[indices[i]]+=lambda*rhs[i];
            if(ks_proyectar_medidas(c,trial))break;
            if(norma(c,t,k,b,trial,rt,jac)<error*(1-1e-4*lambda))break;
            lambda*=.5;
        }while(lambda>1e-8);
        if(lambda<=1e-8)break;
        memcpy(z,trial,(size_t)n*sizeof(double));
    }
    if(rc)memcpy(z,hold,(size_t)n*sizeof(double));
    return rc;
}
