#include "interno.h"
/* §I.6, §III.12: eliminación de rango con los mismos pivotes, escalas y
 * precisión extendida que la ruta original. Se conserva la transformación,
 * no una inversa. Los RHS posteriores repiten las operaciones en igual orden. */
void ks_rango_liberar(Rango *s){free(s->mem);free(s->indices);memset(s,0,sizeof(*s));}
int ks_rango_copiar(Rango *d,const Rango *s){
    if(!s->n)return 0;
    ks_rango_liberar(d);d->n=s->n;d->filas=s->filas;d->estado=s->estado;
    d->mem=malloc(((size_t)s->n*s->n+3*(size_t)s->n)*sizeof(long double));
    d->indices=malloc(2*(size_t)s->n*sizeof(int));
    if(!d->mem||!d->indices){ks_rango_liberar(d);return -1;}
    memcpy(d->mem,s->mem,((size_t)s->n*s->n+3*(size_t)s->n)*sizeof(long double));
    memcpy(d->indices,s->indices,2*(size_t)s->n*sizeof(int));return 0;
}
int ks_rango_factorizar(Rango *s,const double *entrada,int n,int requeridas,double tol){
    int row=0,col,i,j,p;long double max,v,tmp,*a,*esc,*diag;
    if(s->n!=n){ks_rango_liberar(s);s->mem=malloc(((size_t)n*n+3*(size_t)n)*sizeof(long double));s->indices=malloc(2*(size_t)n*sizeof(int));if(!s->mem||!s->indices){ks_rango_liberar(s);return -1;}s->n=n;}
    a=s->mem;esc=a+(size_t)n*n;diag=esc+n;s->estado=0;
    for(i=0;i<n;i++){
        max=0;for(j=0;j<n;j++){a[(size_t)i*n+j]=entrada[(size_t)i*n+j];max=MAXIMO(max,fabsl(a[(size_t)i*n+j]));}
        esc[i]=max>0?max:1;
        if(max>0)for(j=0;j<n;j++)a[(size_t)i*n+j]/=max;
    }
    for(col=0;col<n;col++){
        p=row;max=0;
        for(i=row;i<n;i++)if(fabsl(a[(size_t)i*n+col])>max){max=fabsl(a[(size_t)i*n+col]);p=i;}
        if(max<tol){if(col<requeridas){s->estado=-2;break;}continue;}
        s->indices[row]=col;s->indices[n+row]=p;
        if(p!=row)for(j=col;j<n;j++){tmp=a[(size_t)p*n+j];a[(size_t)p*n+j]=a[(size_t)row*n+j];a[(size_t)row*n+j]=tmp;}
        v=a[(size_t)row*n+col];diag[row]=v;
        for(j=col;j<n;j++)a[(size_t)row*n+j]/=v;
        for(i=row+1;i<n;i++){
            v=a[(size_t)i*n+col];if(v==0)continue;
            for(j=col+1;j<n;j++)a[(size_t)i*n+j]-=v*a[(size_t)row*n+j];
            /* El multiplicador ocupa la entrada que la eliminación anulaba. */
        }
        row++;if(row==n)break;
    }
    s->filas=row;return s->estado;
}
int ks_rango_resolver(Rango *s,double *salida){
    int n=s->n,row=s->filas,i,j,col,p;long double *a=s->mem,*esc=a+(size_t)n*n,*diag=esc+n,*b=diag+n,tmp;
    if(s->estado)return s->estado;
    for(i=0;i<n;i++)b[i]=salida[i]/esc[i];
    for(i=0;i<row;i++){
        col=s->indices[i];p=s->indices[n+i];tmp=b[p];b[p]=b[i];b[i]=tmp;b[i]/=diag[i];
        for(j=i+1;j<n;j++)b[j]-=a[(size_t)j*n+col]*b[i];
    }
    for(i=row;i<n;i++)if(fabsl(b[i])>1e-7)return -3;
    for(i=row-1;i>=0;i--)for(j=i+1;j<row;j++)b[i]-=a[(size_t)i*n+s->indices[j]]*b[j];
    for(i=row-1;i>=0;i--)b[s->indices[i]]=b[i];
    for(col=0,i=0;col<n;col++){if(i<row&&s->indices[i]==col)i++;else b[col]=0;}
    for(i=0;i<n;i++)salida[i]=(double)b[i];
    return 0;
}
