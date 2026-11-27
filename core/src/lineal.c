#include "interno.h"
/* LU densa con pivoteo parcial escalado por filas. Nunca se forma A^-1 (§I.9). */ static int factorizar(Lineal *s,const double *a,int n) {
    int i,j,k,p,nj,u;
    double mejor,v,tmp,*esc;
    if(ks_lineal_reservar(s,n))return -1;
    esc=s->esc;
    memcpy(s->lu,a,(size_t)n*n*sizeof(double));
    for(i=0;i<n;i++) {
        esc[i]=0;
        for(j=0;j<n;j++)esc[i]=MAXIMO(esc[i],fabs(a[i*n+j]));
        if(esc[i]==0) {
            return -1;
        }
    }
    for(k=0;k<n;k++) {
        p=k;
        mejor=0;
        for(i=k;i<n;i++) {
            v=fabs(s->lu[i*n+k])/esc[i];
            if(v>mejor) {
                mejor=v;
                p=i;
            }
        }
        if(mejor<1e-14) {
            return -1;
        }
        s->piv[k]=p;
        if(p!=k) {
            for(j=0;j<n;j++) {
                tmp=s->lu[k*n+j];
                s->lu[k*n+j]=s->lu[p*n+j];
                s->lu[p*n+j]=tmp;
            }
            tmp=esc[k];
            esc[k]=esc[p];
            esc[p]=tmp;
        }
        /* §I.9: omitir productos por ceros exactos conserva el orden de
         * todas las restas no nulas. El pivoteo y los umbrales no cambian. */
        nj=0;for(j=k+1;j<n;j++)if(s->lu[k*n+j]!=0)s->patron[nj++]=j;
        for(i=k+1;i<n;i++) {
            if(s->lu[i*n+k]==0)continue;
            s->lu[i*n+k]/=s->lu[k*n+k];
            for(u=0;u<nj;u++){j=s->patron[u];s->lu[i*n+j]-=s->lu[i*n+k]*s->lu[k*n+j];}
        }
    }
    {
        size_t q=0;
        for(i=0;i<n;i++) {
            s->filas[i]=q;
            for(j=0;j<i;j++)if(s->lu[i*n+j]!=0)s->patron[q++]=j;
            s->filas[n+1+i]=q;
            for(j=i+1;j<n;j++)if(s->lu[i*n+j]!=0)s->patron[q++]=j;
        }
        s->filas[n]=q;s->dim=n;
    }
    return 0;
}
static void resolver(const Lineal *s,double *b,int n) {
    int i,j,p;size_t q;
    double v;
    for(i=0;i<n;i++) {
        p=s->piv[i];
        v=b[p];
        b[p]=b[i];
        b[i]=v;
        for(q=s->filas[i];q<s->filas[n+1+i];q++){j=s->patron[q];b[i]-=s->lu[i*n+j]*b[j];}
    }
    for(i=n-1;i>=0;i--) {
        for(q=s->filas[n+1+i];q<s->filas[i+1];q++){j=s->patron[q];b[i]-=s->lu[i*n+j]*b[j];}
        b[i]/=s->lu[i*n+i];
    }
}
static void liberar(Lineal *s) {
    free(s->lu);
    free(s->piv);
    free(s->esc);free(s->patron);free(s->filas);s->patron=NULL;s->filas=NULL;s->dim=0;
    s->esc=NULL;s->capacidad=0;
    s->lu=NULL;
    s->piv=NULL;
}
const SolverLineal ks_lu_densa= {
    factorizar,resolver,liberar
};
/* Eliminación de rango para inicialización de índice 1/2 (§I.6).
 * Se permiten derivadas algebraicas libres; ninguna variable física libre.
 * Filas escaladas y pivoteo parcial. Inconsistencia siempre es error. */
/* §III.12: precisión extendida sólo al eliminar el descriptor aumentado;
 * evita contaminar corrientes inicialmente nulas con derivadas grandes.
 * Los umbrales 1e-13 y 1e-7 y la API double se mantienen. */
int ks_resolver_rango(double *entrada,double *salida,int n,int requeridas,double tol) {
    int row=0,col,i,j,p,*piv=(int*)malloc((size_t)n*sizeof(int));
    long double max,v,tmp,*a,*b,*mem;
    mem=malloc(((size_t)n*n+n)*sizeof(long double));
    if(!piv||!mem) {
        free(piv);
        free(mem);
        return -1;
    }
    a=mem;
    b=a+(size_t)n*n;
    for(i=0;i<n;i++) {
        b[i]=salida[i];
        for(j=0;j<n;j++)a[(size_t)i*n+j]=entrada[(size_t)i*n+j];
    }
    for(i=0;i<n;i++) {
        max=0;
        for(j=0;j<n;j++)max=MAXIMO(max,fabsl(a[i*n+j]));
        if(max>0) {
            for(j=0;j<n;j++)a[i*n+j]/=max;
            b[i]/=max;
        }
    }
    for(col=0;col<n;col++) {
        p=row;
        max=0;
        for(i=row;i<n;i++)if(fabsl(a[i*n+col])>max) {
            max=fabsl(a[i*n+col]);
            p=i;
        }
        if(max<tol) {
            if(col<requeridas) {
                free(piv);
                free(mem);
                return -2;
            }
            continue;
        }
        if(p!=row) {
            for(j=col;j<n;j++) {
                tmp=a[p*n+j];
                a[p*n+j]=a[row*n+j];
                a[row*n+j]=tmp;
            }
            tmp=b[p];
            b[p]=b[row];
            b[row]=tmp;
        }
        piv[row]=col;
        v=a[row*n+col];
        for(j=col;j<n;j++)a[row*n+j]/=v;
        b[row]/=v;
        for(i=row+1;i<n;i++) {
            v=a[i*n+col];
            if(v==0)continue;
            for(j=col;j<n;j++)a[i*n+j]-=v*a[row*n+j];
            b[i]-=v*b[row];
        }
        row++;
        if(row==n)break;
    }
    for(i=row;i<n;i++)if(fabsl(b[i])>1e-7) {
        free(piv);
        free(mem);
        return -3;
    }
    /* Reutiliza el RHS como solución; las columnas libres quedan a cero. */ for(i=row-1;i>=0;i--) {
        col=piv[i];
        for(j=i+1;j<row;j++)b[i]-=a[i*n+piv[j]]*b[j];
    }
    for(i=row-1;i>=0;i--) {
        col=piv[i];
        b[col]=b[i];
    }
    for(col=0,i=0;col<n;col++) {
        if(i<row&&piv[i]==col)i++;
        else b[col]=0;
    }
    for(i=0;i<n;i++)salida[i]=(double)b[i];
    free(piv);
    free(mem);
    return 0;
}

/* Espacio propio de cada sistema lineal; no asigna durante una factorización
 * si ya tiene capacidad. El dimensionamiento se confirma sólo al completarse. */
int ks_lineal_reservar(Lineal *s,int n) {
    if(n>s->capacidad) {
        double *lu=realloc(s->lu,(size_t)n*n*sizeof(double));
        int *piv;double *esc;
        if(!lu)return -1;
        s->lu=lu;
        piv=realloc(s->piv,(size_t)n*sizeof(int));if(!piv)return -1;s->piv=piv;
        esc=realloc(s->esc,(size_t)n*sizeof(double));if(!esc)return -1;s->esc=esc;
        int *patron=realloc(s->patron,(size_t)n*n*sizeof(int));size_t *filas;
        if(!patron)return -1;
        s->patron=patron;
        filas=realloc(s->filas,2*((size_t)n+1)*sizeof(size_t));if(!filas)return -1;s->filas=filas;
        s->capacidad=n;
    }
    return 0;
}
