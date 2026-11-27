#ifndef KS_INTERNO_H
#define KS_INTERNO_H
#include "kapsim.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <float.h>
#include <stdarg.h>
#include <limits.h>
#define KS_NOMBRE 80
#define KS_PI_NUM 3.14159265358979323846264338327950288
#define MAXIMO(a,b) ((a)>(b)?(a):(b))
#define MINIMO(a,b) ((a)<(b)?(a):(b))
typedef struct {
    char nombre[KS_NOMBRE];
    int dominio,ref,z;
}
Nodo;
typedef struct {
    ks_modelo_dinamico contrato;
    int *nodos,*mapa;
    double *E,*K,*b,*evaluacion;
    size_t cap_evaluacion;
    void *propiedad;
    int tipo_maquina,base_sensores,eventos_angulares;
}
ModeloExterno;
typedef struct {
    char nombre[KS_NOMBRE];
    ks_config cfg;
    int rama, rama2, estado, salida, orden, modo, muestras, generacion;
    double *memoria,*a,*b, retenido, entrada_previa;
    size_t nmem;
    ModeloExterno *externo;
}
Componente;
typedef struct {
    int a,b;
    double k;
}
Acoplamiento;
typedef struct {
    double t,valor;
    int tipo,id,generacion;
    uint64_t indice,serie;
}
Evento;
typedef struct {
    double t;
    int id,antes,despues,tipo;
    double paso,error;
}
Registro;
typedef struct {
    double *lu,*esc;
    int *piv,*patron,capacidad,dim;size_t *filas;
}
Lineal;
typedef struct {
    double *datos;size_t capacidad;
    int *indices;size_t cap_indices;
    Lineal lu;
} Espacio;
typedef struct {
    long double *mem;int *indices,n,filas,estado;
} Rango;
typedef struct {
    uint64_t clave,uso;
    double h;
    int metodo,valido;
    int *modos;
    Lineal sistema;
    Rango rango;
}
Cache;
struct ks_resultado {
    ks_circuito *dueno;
    size_t filas,capacidad;
    int columnas;
    char (*nombres)[KS_NOMBRE];
    double *datos;
    int *seleccion,ns;
};
struct ks_circuito {
    Nodo *nodos;
    Componente *comp;
    Acoplamiento *acop;
    int nn,nc,nac,n,compilado,iniciado,nd;
    int *dinamica,*orden_senales,norden;
    double *ic,*z,t,h;
    size_t cap_nodos,cap_comp,cap_acop,cap_variables,cap_seleccion;
    int fallo_memoria,max_iter_modos,max_busqueda_modos;
    int reinicio,cambio_evento;
    int masa_comprobada,masa_regular;
    int nr_valido,nr_metodo;double nr_h;uint64_t nr_firma;
    ks_observador_progreso observador;void *contexto_observador;uint32_t cada_progreso;
    int nshockley,newton_limites[4],en_homotopia;
    double gmin_homotopia,ultimo_residuo;uint64_t etapas_homotopia;
    int *superficies,nsuperficies,curva_control,hay_seno,limite_anotado,aviso_interior,newton_sin_reuso;
    double limite_periodico;
    uint64_t reusos_newton;
    Espacio w_paso,w_alg,w_denso,w_inicio;
    int *modos_work;size_t cap_modos_work;
    double *mat_mem;
    int *modos_lineales;
    size_t *pos_lineales,n_pos_lineales,*pos_no_lineales,n_pos_no_lineales;
    unsigned char *mascara_no_lineal;
    size_t cap_pos_no_lineales,cap_mascara_no_lineal;

    unsigned char *mascara_lineal,*filas_nl;
    size_t cap_mat,cap_modos_lineales,cap_pos_lineales,cap_mascara_lineal,cap_filas_nl;
    int mat_n,mat_nc,mat_valida,patron_valido;
    int *complementarios;
    ks_opciones op;
    ks_estadisticas estad;
    uint64_t rendimiento[6];
    Evento *cola;
    size_t ncola,capcola;
    uint64_t serie;
    Registro *reg;
    size_t nreg,capreg;
    Cache *cache;
    int ncache;
    uint64_t uso;
    ks_resultado resultado;
    char error[2048];
    char (*seleccion)[KS_NOMBRE];
    int nseleccion;
};
struct ks_estado {
    const ks_circuito *dueno;
    int n;
    double t,h;
    int reinicio;
    uint64_t serie;
    Componente *comp;
    double *z;
    Evento *cola;
    size_t ncola;
    ks_estadisticas estad;
    uint64_t rendimiento[6];
    size_t filas,nreg;
    int nc;
    ks_opciones op;
    double *historial;
    Registro *registro;
    int newton_limites[4];double ultimo_residuo;uint64_t etapas_homotopia;
    int limite_anotado,aviso_interior,newton_sin_reuso;uint64_t reusos_newton;
    Cache *cache;int ncache;uint64_t uso;
    Lineal nr;int nr_valido,nr_metodo,*nr_modos;double nr_h;uint64_t nr_firma;
};
int ks_error(ks_circuito *c,const char *fmt,...);
int ks_reservar(void **p,size_t *cap,size_t necesidad,size_t ancho);
void ks_liberar_modelo(ModeloExterno *m);
/* Interfaz reemplazable: KLU puede aportar las mismas operaciones (§I.9). */ typedef struct {
    int (*factorizar)(Lineal*,const double*,int);
    void (*resolver)(const Lineal*,double*,int);
    void (*liberar)(Lineal*);
}
SolverLineal;
extern const SolverLineal ks_lu_densa;
double ks_onda_valor(const Componente *d,double t,int lado);
double ks_onda_derivada(const Componente *d,double t,int lado);
int ks_preparar_espacios(ks_circuito *c);
void ks_liberar_espacios(ks_circuito *c);
int ks_lineal_reservar(Lineal *s,int n);
int ks_copiar_lineal(Lineal *destino,const Lineal *origen);
int ks_copiar_cache(Cache **destino,const Cache *origen,int cantidad,int modos);
void ks_liberar_cache(Cache *cache,int cantidad);
int ks_matrices(ks_circuito *c,double t,int lado,double **e,double **k,double *b);
double ks_norma_algebraica(ks_circuito *c,const double *k,const double *b,const double *z,double *r,const double *jac);
void ks_limpiar_jacobiano(ks_circuito *c,double *j);
void ks_estampar_directo(ks_circuito *c,double t,int lado,double *E,double *K,double *b);
void ks_estampar(ks_circuito *c,double t,int lado,double *E,double *K,double *b);
void ks_no_lineal(ks_circuito *c,double t,const double *z,double *r,double *j);
int ks_localizar_denso(ks_circuito *c,double t,const double *z,double *fin,int metodo,int *temporal,double *cand,double *tmp,int *activar,int *evento);
int ks_es_no_lineal(const ks_circuito *c);
int ks_algebraico(ks_circuito *c,double t,int lado,double *z);
int ks_consistente(ks_circuito *c,double t,int lado,double *z);
int ks_paso(ks_circuito *c,double t,const double *z,double h,int metodo,int lado,double *out);
int ks_estabilizar(ks_circuito *c,double t,int lado,double *z,int registrar);
double ks_superficie(ks_circuito *c,int id,const double *z);
int ks_encolar(ks_circuito *c,Evento e);
Evento ks_extraer(ks_circuito *c);
int ks_programar(ks_circuito *c);
int ks_eventos_tiempo(ks_circuito *c,double *previo);
int ks_reaccionar_muerto(ks_circuito *c,const double *z);
int ks_anotar(ks_circuito *c,int id,int antes,int despues,int tipo);
void ks_limpiar_resultado(ks_resultado *r);
int ks_preparar_resultado(ks_circuito *c);
int ks_registrar(ks_circuito *c,int lado);
int ks_proyectar_medidas(ks_circuito *c,double *candidato);
double ks_senal(const ks_circuito *c,int id,const double *z);
int ks_factorizar(ks_circuito *c,Lineal *s,const double *a,int n);
int ks_rango(ks_circuito *c,double *a,double *b,int n,int requeridas,double tol);
int ks_resolver_rango(double *a,double *b,int n,int requeridas,double tol);
#endif

int ks_rango_factorizar(Rango *s,const double *a,int n,int requeridas,double tol);
int ks_rango_resolver(Rango *s,double *b);
void ks_rango_liberar(Rango *s);
int ks_rango_copiar(Rango *d,const Rango *s);

int ks_modo_matriz(const Componente *m);
uint64_t ks_firma_lineal(const ks_circuito *c);

int ks_preparar_superficies(ks_circuito *c);
double ks_limite_superficies(ks_circuito *c,const double *z);
void ks_fuentes_densas(ks_circuito *c,double t,int lado,double *z);

double ks_pnjlim(double nuevo,double previo,double vt,double is);
double ks_amortiguar_union(const ks_circuito *c,const double *z,const double *delta);
