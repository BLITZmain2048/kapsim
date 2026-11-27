#ifndef KAPSIM_H
#define KAPSIM_H
/* API C99, ABI 1. Convenciones: informe §I.2, §II.1, §III.1–III.2.
 * SI instantáneo; v=vp-vn, i de p a n; potencia absorbida v*i.
 * Los identificadores y punteros pertenecen a su circuito. No hay estado global. */
#include <stddef.h>
#include <stdint.h>
#if defined(_WIN32) && defined(KS_COMPILAR_DLL)
#define KS_API __declspec(dllexport)
#elif defined(_WIN32) && !defined(KS_ESTATICO)
#define KS_API __declspec(dllimport)
#else
#define KS_API
#endif
#ifdef __cplusplus
extern "C" {
#endif
    typedef struct ks_circuito ks_circuito;
    typedef struct ks_resultado ks_resultado;
    typedef struct ks_estado ks_estado;
    typedef enum {
        KS_ELECTRICO=0,KS_ROTACIONAL=1,KS_TERMICO=2
    }
    ks_dominio;
    typedef struct {
        uint64_t pasos_aceptados,pasos_rechazados,eventos,iteraciones_newton,factorizaciones,aciertos_cache;
    }
    ks_estadisticas;
    KS_API ks_circuito *ks_crear(void);
    KS_API void ks_destruir(ks_circuito *c);
    KS_API const char *ks_ultimo_error(const ks_circuito *c);
    typedef enum {
        KS_R, KS_C, KS_L, KS_V, KS_I, KS_TRANSFORMADOR, KS_INTERRUPTOR, KS_DIODO, KS_SHOCKLEY, KS_SCR, KS_INERCIA, KS_FRICCION, KS_PAR, KS_VELOCIDAD, KS_EJE, KS_AMPERIMETRO, KS_VOLTIMETRO, KS_SENSOR_VELOCIDAD, KS_SENSOR_ANGULO, KS_CONSTANTE, KS_GANANCIA, KS_SUMA, KS_PRODUCTO, KS_INTEGRADOR, KS_TRANSFERENCIA, KS_SATURACION, KS_COMPARADOR, KS_PI, KS_INTEGRADOR_DISCRETO, KS_TRANSFERENCIA_DISCRETA, KS_ZOH, KS_RETARDO, KS_PWM, KS_TIEMPO_MUERTO, KS_CANAL_IGBT, KS_EXTERNO, KS_CLARKE, KS_PARK, KS_INVERSA_PARK, KS_MODULADOR_TRIFASICO, KS_SENSOR_MAQUINA, KS_HALL, KS_PLL
    }
    ks_tipo;
    typedef enum {
        KS_DC, KS_SENO_PICO, KS_SENO_RMS, KS_ESCALON, KS_PWL
    }
    ks_onda;
    /* Parámetros genéricos versionados (ABI 1). Siempre inicializar con ks_configurar.
 * p: R/C/L/J/B: valor, IC; transformador: n; eje: k,c,theta0;
 * switch/diodo/SCR/IGBT: Ron,Goff,Vf; Shockley: Is,n,VT,Rs;
 * seno: amplitud,f,phi,offset; escalón: antes,después,t0;
 * PI: Kp,Ki,Kaw,min,max,I0; integrador discreto: IC,método 0 FE/1 BE/2 Tustin;
 * PWM: centrado 0/1; retardo: muestras,IC; tiempo muerto: segundos;
 * saturación: min,max; suma: pesos p[0..7]. Ts y origen son independientes de h.
 * Transferencias: a,b en s descendente (continua) o z^-1 ascendente (discreta).
 * PWL: a contiene tiempos [s], b valores [V/A], longitudes iguales; use ks_agregar_dinamico para tamaño arbitrario. */
    typedef struct {
        uint32_t tamano;
        int tipo;
        int nodos[4];
        int entradas[8];
        double p[16];
        double a[16], b[16];
        int na, nb, onda;
        double periodo, origen;
    }
    ks_config;
    typedef struct {
        uint32_t tamano;
        int metodo;
        /* 0 trapezoidal; 1 Euler implícito. */ int adaptativo;
        double rtol, atol_potencial, atol_flujo, atol_estado;
        double paso_max, paso_min, tiempo_final, tolerancia_evento;
        int cache_max, pasos_max;
    }
    ks_opciones;
    /* Diagnóstico: 1 fuerza Jacobiano/LU nuevos por corrección Newton; 0 restaura el reuso.
     * Independiente de cache_max. El accesor cuenta sólo reusos privados. */
    KS_API int ks_newton_sin_reuso(ks_circuito *c,int activo);
    KS_API int ks_reutilizaciones_newton(const ks_circuito *c,uint64_t *cantidad);
    /* Límites por ruta; continuacion=0 desactiva el respaldo gmin. ABI 1 intacta. */
    KS_API int ks_limites_newton(ks_circuito *c,int paso,int algebraico,int consistencia,int continuacion);
    KS_API int ks_diagnostico_newton(const ks_circuito *c,uint64_t *etapas,double *gmin,double *residuo);
    /* Observador en puntos aceptados; devolver !=0 solicita cancelación.
     * No modificar el circuito desde el observador. No cambia la malla. */
    typedef int (*ks_observador_progreso)(void *contexto,double tiempo,double final);
    KS_API int ks_observar_progreso(ks_circuito *c,ks_observador_progreso fn,void *contexto,uint32_t cada);
    KS_API const char *ks_version(void);
    KS_API ks_circuito *ks_crear(void);
    KS_API void ks_destruir(ks_circuito *c);
    KS_API void ks_configurar(ks_config *p, int tipo);
    KS_API void ks_opciones_defecto(ks_opciones *p);
    KS_API int ks_nodo(ks_circuito *c, const char *nombre, int dominio, int referencia);
    KS_API int ks_buscar_nodo(const ks_circuito *c, const char *nombre);
    KS_API int ks_agregar(ks_circuito *c, const char *nombre, const ks_config *p);
    KS_API int ks_buscar_componente(const ks_circuito *c, const char *nombre);
    KS_API int ks_conectar(ks_circuito *c, int destino, int puerto, int origen);
    KS_API int ks_acoplar(ks_circuito *c, int l1, int l2, double k);
    KS_API int ks_compilar(ks_circuito *c);
    KS_API ks_resultado *ks_simular(ks_circuito *c, const ks_opciones *p);
    KS_API int ks_iniciar(ks_circuito *c, const ks_opciones *p);
    KS_API int ks_avanzar(ks_circuito *c, double hasta);
    KS_API ks_estado *ks_guardar(const ks_circuito *c);
    KS_API int ks_restaurar(ks_circuito *c, const ks_estado *s);
    KS_API void ks_liberar_estado(ks_estado *s);
    KS_API const ks_resultado *ks_resultados(const ks_circuito *c);
    KS_API void ks_estadistica(const ks_circuito *c, ks_estadisticas *s);
    /* Rendimiento: paso, LU reales, rango, pruebas de masa, consistencias, refrescos.
     * Cada factorización intentada cuenta, incluidas las fallidas. ABI 1 intacta. */
    KS_API int ks_contadores_rendimiento(const ks_circuito *c,uint64_t *valores,size_t cantidad);
    /* Resultado propiedad del circuito, válido hasta la siguiente inicialización.
 * Filas con lado=-1/+1 representan t-/t+; lado=0: intervalo suave. */
    KS_API size_t ks_filas(const ks_resultado *r);
    KS_API int ks_columnas(const ks_resultado *r);
    KS_API const char *ks_nombre_columna(const ks_resultado *r, int j);
    KS_API const double *ks_datos(const ks_resultado *r);
    KS_API int ks_escribir_csv(const ks_resultado *r, const char *ruta);
    KS_API int ks_escribir_eventos(const ks_circuito *c, const char *ruta);
    KS_API int ks_salida(ks_circuito *c, const char *nombre);
    /* selección CSV */ KS_API int ks_leer(ks_circuito *c, const char *ruta, ks_opciones *p);
    /* Transformaciones §III.2, invariantes en amplitud, componente cero incluida. */ KS_API int ks_clarke(const double abc[3], double ab0[3]);
    KS_API int ks_park(const double ab0[3], double theta, double dq0[3]);
    KS_API int ks_inversa_park(const double dq0[3], double theta, double abc[3]);
    KS_API int ks_modular_trifasico(const double v[3], double vdc, double d[3]);
    /* Extensión suave para máquinas de fase 2 (§III.3, §III.12, §VI.2).
 * Orden local: potenciales de puertos y después incógnitas internas. Filas
 * de puertos aportan flujos a KCL. E,K,b se copian; E debe ser constante,
 * con filas no nulas sólo en estados internos marcados diferenciales.
 * El callback suma N(t,z) y dN/dz locales, con contexto inmutable.
 * No debe modificar el modelo, confirmar estados ni crear eventos.
 * Las memorias dinámicas viven en z y participan en save/restore global. */
    typedef void (*ks_no_lineal_modelo)(double t,const double *z,double *residuo,double *jacobiano,const void *contexto);
    typedef struct {
        uint32_t tamano;
        int puertos,internas;
        int dominios[8],diferenciales[32];
        double iniciales[32];
        const double *E,*K,*b;
        ks_no_lineal_modelo no_lineal;
        const void *contexto;
    }
    ks_modelo;
    KS_API int ks_agregar_modelo(ks_circuito *c,const char *nombre,const int *nodos,const ks_modelo *modelo);
    /* ABI ampliada sin romper las estructuras de compatibilidad de fase 1.
     * No hay cotas fijas de coeficientes, puertos ni estados internos. Se copian
     * los vectores; sus tamaños están limitados por memoria y el índice int. */
    typedef struct {
        uint32_t tamano;
        int puertos,internas;
        const int *dominios,*diferenciales;
        const double *iniciales,*E,*K,*b;
        ks_no_lineal_modelo no_lineal;
        const void *contexto;
    }
    ks_modelo_dinamico;
    KS_API int ks_agregar_dinamico(ks_circuito *c,const char *nombre,const ks_config *config,const double *a,int na,const double *b,int nb);
    KS_API int ks_agregar_modelo_dinamico(ks_circuito *c,const char *nombre,const int *nodos,const ks_modelo_dinamico *modelo);
    KS_API int ks_modular_trifasico_saturado(const double v[3],double vdc,double d[3],int *limitado);
    /* §II.4.3: continuación C1 de exp(x), compartida por residuo y jacobiano. */ KS_API int ks_exponencial_limitada(double x,double *valor,double *derivada);
    KS_API int ks_limites_modos(ks_circuito *c,int iteraciones,int busqueda);
    /* Máquinas EMT, §III.1–III.12. Convención de motor; SI instantáneo.
     * Pares de polos, Clarke invariante en amplitud, Park con q=-sin(theta).
     * Los puertos mecánicos son eje, referencia. J se conecta por separado.
     * Puertos: DC fija ap,an,eje,ref; DC campo ap,an,fp,fn,eje,ref;
     * PMSM/BLDC abc,[neutro si accesible],eje,ref;
     * inducción abc,[abc rotor referido si bobinado],eje,ref;
     * síncrona abc,fp,fn,eje,ref. Estrellas aisladas: suma iabc=0.
     * Ld es La en DC, Ls total en inducción; Lr total referido.
     * Síncrona: matriz L fundamental de orden 5 o 6 y R del mismo orden,
     * [d,q,f,kd,kq,(kq2)]. Se exige G L simétrica definida positiva.
     * Los vectores iniciales son corrientes físicas abc; C calcula los flujos.
     * marco inducción: 0 estacionario, 1 rotor, 2 síncrono (omega_marco).
     * forma BLDC: 0 trapezoidal, 1 sinusoidal. */
    typedef enum {
        KS_DC_FIJA,KS_DC_CAMPO,KS_PMSM,KS_INDUCCION,KS_SINCRONA,KS_BLDC
    }
    ks_tipo_maquina;
    typedef struct {
        uint32_t tamano;
        int tipo,pares_polos,marco,forma,neutro,cero,rotor_bobinado,orden;
        double R,Ld,Lq,L0,psi_m,Rr,Lr,Lm,Rf,Lf,Laf,omega_marco,theta0;
        double ic_abc[3],ic_rotor[3],ic_campo,ic_amortiguadores[3];
        const double *inductancias,*resistencias;
    }
    ks_maquina_config;
    KS_API void ks_maquina_defecto(ks_maquina_config *p,int tipo);
    KS_API int ks_agregar_maquina(ks_circuito *c,const char *nombre,const int *nodos,int cantidad,const ks_maquina_config *p);
    /* Variante explícita que permite resistencias nulas; conserva R>=0. */
    KS_API int ks_agregar_maquina_ideal(ks_circuito *c,const char *nombre,const int *nodos,int cantidad,const ks_maquina_config *p);
    /* Canales: Te,w,theta_e,id,iq,ia,ib,ic,Wmag,Pcobre,psi_d,psi_q = 0..11;
     * Hall a,b,c = 12..14, sólo BLDC, con cruces angulares como eventos. */
    KS_API int ks_sensor_maquina(ks_circuito *c,const char *nombre,int maquina,int canal);
    /* Cargas pasivas §III.4: tipo 0 k*w*abs(w), tipo 1 k*tanh(w/epsilon). */ KS_API int ks_carga_rotacional(ks_circuito *c,const char *nombre,int eje,int referencia,int tipo,double k,double epsilon);
    KS_API int ks_reductor(ks_circuito *c,const char *nombre,const int nodos[4],double relacion);
#ifdef __cplusplus
}
#endif
#endif
