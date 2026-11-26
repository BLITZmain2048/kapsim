#include "interno.h"
/* Regresión de pivotes sucesivos: P se aplica completo antes de resolver L. */ int main(void) {
    const double A[9]= {
        1,2,3,4,5,8,10,11,12
    };
    double b[3]= {
        14,38,68
    };
    Lineal lu= {
        0
    };
    int i;
    if(ks_lu_densa.factorizar(&lu,A,3))return 1;
    ks_lu_densa.resolver(&lu,b,3);
    ks_lu_densa.liberar(&lu);
    for(i=0;i<3;i++)if(fabs(b[i]-(i+1))>1e-12) {
        fprintf(stderr,"LU pivotes sucesivos: x[%d]=%.17g, esperado %d\n",i,b[i],i+1);
        return 1;
    }
    puts("LU con permutaciones sucesivas: correcta");
    return 0;
}
