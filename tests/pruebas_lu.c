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
    /* §I.6: el factor de rango conserva la eliminación original para varios
     * RHS, pivotes, columnas libres y un RHS inconsistente. */
    {
        double A[36],b[6],ref[6];Rango rango={0},copia={0};int caso,i,j,k;
        for(caso=0;caso<20;caso++) {
            memset(A,0,sizeof(A));
            for(i=0;i<4;i++)for(j=0;j<6;j++)A[((i+caso)%4)*6+j]=(i==j?5.:.02*(i+1)*(j+1))*(i+1);
            if(ks_rango_factorizar(&rango,A,6,4,1e-13))return 2;
            if(ks_rango_copiar(&copia,&rango))return 3;
            for(k=0;k<4;k++) {
                for(i=0;i<6;i++){b[i]=0;for(j=0;j<6;j++)b[i]+=A[i*6+j]*(j+k+1);ref[i]=b[i];}
                if(ks_resolver_rango(A,ref,6,4,1e-13)||ks_rango_resolver(k%2?&rango:&copia,b))return 4;
                for(i=0;i<6;i++)if(fabs(b[i]-ref[i])>1e-12)return 5;
            }
            memset(b,0,sizeof(b));b[5]=1;if(ks_rango_resolver(&rango,b)!=-3)return 6;
        }
        ks_rango_liberar(&rango);ks_rango_liberar(&copia);
    }
    puts("LU con permutaciones sucesivas: correcta");
    return 0;
}
