#include "kapsim.h"
#include <math.h>
#include <stdio.h>
#include <string.h>
#define COMPROBAR(x) do{if(!(x)){fprintf(stderr,"Fallo C, línea %d: %s\n",__LINE__,#x);return 1;}}while(0)
int main(void) {
    ks_circuito *c=ks_crear();
    ks_config q;
    ks_opciones op;
    ks_resultado *r;
    double abc[3]= {
        1,-.5,-.5
    },ab[3],dq[3],vuelta[3];
    int g,a,b;
    COMPROBAR(c);
    g=ks_nodo(c,"g",KS_ELECTRICO,1);
    a=ks_nodo(c,"a",KS_ELECTRICO,0);
    b=ks_nodo(c,"b",KS_ELECTRICO,0);
    ks_configurar(&q,KS_V);
    q.nodos[0]=a;
    q.nodos[1]=g;
    q.p[0]=1;
    COMPROBAR(ks_agregar(c,"V",&q)>=0);
    ks_configurar(&q,KS_R);
    q.nodos[0]=a;
    q.nodos[1]=b;
    q.p[0]=1;
    COMPROBAR(ks_agregar(c,"R",&q)>=0);
    ks_configurar(&q,KS_C);
    q.nodos[0]=b;
    q.nodos[1]=g;
    q.p[0]=1;
    COMPROBAR(ks_agregar(c,"C",&q)>=0);
    ks_opciones_defecto(&op);
    op.tiempo_final=1;
    op.paso_max=.01;
    op.adaptativo=0;
    r=ks_simular(c,&op);
    if(!r)fprintf(stderr,"%s\n",ks_ultimo_error(c));
    COMPROBAR(r);
    COMPROBAR(ks_filas(r)>100);
    COMPROBAR(ks_datos(r));
    {
        int j,columna=-1;
        for(j=0;j<ks_columnas(r);j++)if(!strcmp(ks_nombre_columna(r,j),"v:b"))columna=j;
        COMPROBAR(columna>=0);
        COMPROBAR(fabs(ks_datos(r)[(ks_filas(r)-1)*(size_t)ks_columnas(r)+columna]-(1-exp(-1)))<4e-6);
    }
    ks_clarke(abc,ab);
    ks_park(ab,.73,dq);
    ks_inversa_park(dq,.73,vuelta);
    COMPROBAR(fabs(vuelta[0]-1)<1e-14);
    COMPROBAR(fabs(vuelta[1]+.5)<1e-14);
    ks_destruir(c);
    puts("API C y transformaciones: correctas");
    return 0;
}
