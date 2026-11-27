#include <stdlib.h>
#include "kapsim.h"
#include <math.h>
#include <stdio.h>
#include <string.h>
#define COMPROBAR(x) do{if(!(x)){fprintf(stderr,"Fallo C, línea %d: %s\n",__LINE__,#x);return 1;}}while(0)
static int avisos=0;
static int observar(void *ctx,double t,double final) {
    avisos++;
    return ctx&&t>=final*.25;
}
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
    COMPROBAR(ks_buscar_nodo(c,"ausente")<0&&strstr(ks_ultimo_error(c),"ausente"));
    COMPROBAR(ks_buscar_componente(c,"ausente")<0&&strstr(ks_ultimo_error(c),"ausente"));
    /* A4: el contrato C diagnostica entradas inválidas sin acceder a NULL. */ ks_configurar(NULL,KS_R);
    ks_opciones_defecto(NULL);
    ks_destruir(NULL);
    ks_liberar_estado(NULL);
    ks_estadistica(NULL,NULL);
    COMPROBAR(ks_nodo(NULL,"a",0,0)<0);
    COMPROBAR(ks_buscar_nodo(NULL,"a")<0);
    COMPROBAR(ks_buscar_componente(NULL,"a")<0);
    COMPROBAR(ks_agregar(NULL,NULL,NULL)<0);
    COMPROBAR(ks_agregar_dinamico(NULL,NULL,NULL,NULL,0,NULL,0)<0);
    COMPROBAR(ks_agregar_modelo(NULL,NULL,NULL,NULL)<0);
    COMPROBAR(ks_agregar_modelo_dinamico(NULL,NULL,NULL,NULL)<0);
    COMPROBAR(ks_conectar(NULL,0,0,0)<0);
    COMPROBAR(ks_acoplar(NULL,0,1,0)<0);
    COMPROBAR(ks_compilar(NULL)<0);
    COMPROBAR(!ks_simular(NULL,NULL));
    COMPROBAR(ks_iniciar(NULL,NULL)<0);
    COMPROBAR(ks_avanzar(NULL,1)<0);
    COMPROBAR(!ks_guardar(NULL));
    COMPROBAR(ks_restaurar(NULL,NULL)<0);
    COMPROBAR(!ks_resultados(NULL));
    COMPROBAR(!ks_filas(NULL)&&!ks_columnas(NULL)&&!ks_datos(NULL));
    COMPROBAR(!ks_nombre_columna(NULL,0));
    COMPROBAR(ks_escribir_csv(NULL,NULL)<0);
    COMPROBAR(ks_escribir_eventos(NULL,NULL)<0);
    COMPROBAR(ks_salida(NULL,NULL)<0);
    COMPROBAR(ks_leer(NULL,NULL,NULL)<0);
    COMPROBAR(ks_limites_modos(NULL,1,1)<0);
    /* §III.12: la ampliación de API conserva el contrato NULL de fase 1.1. */
    ks_maquina_defecto(NULL,KS_PMSM);
    COMPROBAR(ks_agregar_maquina(NULL,NULL,NULL,0,NULL)<0);
    COMPROBAR(ks_sensor_maquina(NULL,NULL,0,0)<0);
    COMPROBAR(ks_carga_rotacional(NULL,NULL,0,0,0,0,0)<0);
    COMPROBAR(ks_reductor(NULL,NULL,NULL,1)<0);
    COMPROBAR(ks_clarke(NULL,ab)<0&&ks_clarke(abc,NULL)<0);
    COMPROBAR(ks_park(NULL,0,dq)<0&&ks_park(abc,NAN,dq)<0);
    COMPROBAR(ks_inversa_park(NULL,0,dq)<0);
    COMPROBAR(ks_modular_trifasico(NULL,1,dq)<0);
    COMPROBAR(ks_modular_trifasico(abc,INFINITY,dq)<0);
    COMPROBAR(ks_modular_trifasico_saturado(abc,1,dq,NULL)<0);
    COMPROBAR(ks_buscar_nodo(c,"inexistente")<0&&strstr(ks_ultimo_error(c),"inexistente"));
    COMPROBAR(ks_buscar_componente(c,NULL)<0&&strlen(ks_ultimo_error(c)));
    g=ks_nodo(c,"g",KS_ELECTRICO,1);
    a=ks_nodo(c,"a",KS_ELECTRICO,0);
    b=ks_nodo(c,"b",KS_ELECTRICO,0);
    ks_configurar(&q,KS_R);
    q.p[0]=NAN;
    COMPROBAR(ks_agregar(c,"no_finito",&q)<0&&strstr(ks_ultimo_error(c),"finito"));
    q.p[0]=INFINITY;
    COMPROBAR(ks_agregar(c,"no_finito",&q)<0);
    {
        double v[3]= {
            0,0,0
        },d[3];
        int j,limitado;
        for(j=0;j<3;j++) {
            v[j]=NAN;
            COMPROBAR(ks_modular_trifasico(v,4,d)<0);
            COMPROBAR(ks_modular_trifasico_saturado(v,4,d,&limitado)<0);
            v[j]=0;
        }
        COMPROBAR(ks_modular_trifasico(NULL,4,d)<0);
        COMPROBAR(ks_modular_trifasico(v,INFINITY,d)<0);
    }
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
    COMPROBAR(!ks_nombre_columna(r,-1)&&strstr(ks_ultimo_error(c),"Columna"));
    COMPROBAR(ks_escribir_csv(r,NULL)<0&&strstr(ks_ultimo_error(c),"CSV"));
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
    {
        size_t cantidad=ks_filas(r)*(size_t)ks_columnas(r);
        double *copia=malloc(cantidad*sizeof(double));
        COMPROBAR(copia);memcpy(copia,ks_datos(r),cantidad*sizeof(double));
        COMPROBAR(ks_observar_progreso(NULL,observar,NULL,1)<0);
        COMPROBAR(ks_observar_progreso(c,observar,NULL,0)<0);
        COMPROBAR(!ks_observar_progreso(c,observar,NULL,7));
        r=ks_simular(c,&op);COMPROBAR(r&&avisos>1);
        COMPROBAR(cantidad==ks_filas(r)*(size_t)ks_columnas(r));
        COMPROBAR(!memcmp(copia,ks_datos(r),cantidad*sizeof(double)));free(copia);
        COMPROBAR(!ks_observar_progreso(c,observar,&avisos,1));
        COMPROBAR(!ks_simular(c,&op));
        COMPROBAR(strstr(ks_ultimo_error(c),"cancelada"));
        COMPROBAR(!ks_observar_progreso(c,NULL,NULL,0));
    }
    ks_destruir(c);
    puts("API C y transformaciones: correctas");
    return 0;
}
