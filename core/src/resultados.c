#include "interno.h"
void ks_limpiar_resultado(ks_resultado *r) {
    if(!r)return;
    free(r->seleccion);
    free(r->nombres);
    free(r->datos);
    memset(r,0,sizeof(*r));
}
int ks_preparar_resultado(ks_circuito *c) {
    int i,j;
    ks_resultado *r=&c->resultado;
    ks_limpiar_resultado(r);
    r->dueno=c;
    r->seleccion=malloc(MAXIMO((size_t)c->nseleccion,1)*sizeof(int));
    if(!r->seleccion)return ks_error(c,"Sin memoria de selección");
    r->columnas=c->n+2;
    r->nombres=calloc((size_t)r->columnas,sizeof(*r->nombres));
    if(!r->nombres)return ks_error(c,"Sin memoria de nombres");
    strcpy(r->nombres[0],"t");
    strcpy(r->nombres[1],"lado");
    for(i=0;i<c->n;i++)snprintf(r->nombres[i+2],KS_NOMBRE,"z:%d",i);
    for(i=0;i<c->nn;i++)if(c->nodos[i].z>=0)snprintf(r->nombres[c->nodos[i].z+2],KS_NOMBRE,"%s:%.67s",c->nodos[i].dominio?"w":"v",c->nodos[i].nombre);
    for(i=0;i<c->nc;i++) {
        Componente *m=&c->comp[i];
        if(m->rama>=0)snprintf(r->nombres[m->rama+2],KS_NOMBRE,"i:%.63s",m->nombre);
        if(m->rama2>=0)snprintf(r->nombres[m->rama2+2],KS_NOMBRE,"i2:%.63s",m->nombre);
        if(m->estado>=0) {
            int n=(m->cfg.tipo==KS_TRANSFERENCIA||m->cfg.tipo==KS_EXTERNO)?m->orden:1;
            for(j=0;j<n;j++)snprintf(r->nombres[m->estado+j+2],KS_NOMBRE,"x:%.63s:%d",m->nombre,j);
        }
        if(m->salida>=0)snprintf(r->nombres[m->salida+2],KS_NOMBRE,"y:%.63s",m->nombre);
    }
    for(i=0;i<c->nseleccion;i++) {
        int found=-1;
        for(j=2;j<r->columnas;j++)if(!strcmp(c->seleccion[i],r->nombres[j]))found=j;
        if(found<0)return ks_error(c,"Salida desconocida: %s",c->seleccion[i]);
        r->seleccion[r->ns++]=found;
    }
    return 0;
}
int ks_registrar(ks_circuito *c,int lado) {
    ks_resultado *r=&c->resultado;
    double *row;
    if(r->filas==r->capacidad) {
        size_t cap=r->capacidad?2*r->capacidad:1024;
        double *v=(double*)realloc(r->datos,cap*(size_t)r->columnas*sizeof(double));
        if(!v)return ks_error(c,"Sin memoria de resultados");
        r->datos=v;
        r->capacidad=cap;
    }
    row=r->datos+r->filas*(size_t)r->columnas;
    row[0]=c->t;
    row[1]=lado;
    memcpy(row+2,c->z,(size_t)c->n*sizeof(double));
    r->filas++;
    return 0;
}
size_t ks_filas(const ks_resultado *r) {
    return r?r->filas:0;
}
int ks_columnas(const ks_resultado *r) {
    return r?r->columnas:0;
}
const char *ks_nombre_columna(const ks_resultado *r,int j) {
    if(!r)return NULL;
    if(j<0||j>=r->columnas) {
        ks_error(r->dueno,"Columna inexistente: %d",j);
        return NULL;
    }
    return r->nombres[j];
}
const double *ks_datos(const ks_resultado *r) {
    return r?r->datos:NULL;
}
int ks_escribir_csv(const ks_resultado *r,const char *ruta) {
    FILE *f;
    size_t i;
    int j,n;
    if(!r)return -1;
    if(!ruta||!r->datos||!r->nombres||!r->dueno->iniciado)return ks_error(r->dueno,"CSV sin resultados válidos o ruta nula");
    if((f=fopen(ruta,"w"))==NULL)return ks_error(r->dueno,"No se puede abrir CSV: %s",ruta);
    n=r->ns?r->ns+2:r->columnas;
    for(j=0;j<n;j++) {
        int k=j<2||!r->ns?j:r->seleccion[j-2];
        fprintf(f,"%s%s",j?",":"",r->nombres[k]);
    }
    fputc('\n',f);
    for(i=0;i<r->filas;i++) {
        for(j=0;j<n;j++) {
            int k=j<2||!r->ns?j:r->seleccion[j-2];
            fprintf(f,"%s%.17g",j?",":"",r->datos[i*(size_t)r->columnas+k]);
        }
        fputc('\n',f);
    }
    j=ferror(f);
    if(fclose(f))j=1;
    return j?ks_error(r->dueno,"Error de escritura CSV: %s",ruta):0;
}
int ks_escribir_eventos(const ks_circuito *c,const char *ruta) {
    FILE *f;
    if(!c)return -1;
    if(!ruta)return ks_error((ks_circuito*)c,"Ruta nula para bitácora");
    f=fopen(ruta,"w");
    size_t i;
    int rc;
    if(!f)return ks_error((ks_circuito*)c,"No se puede abrir bitácora: %s",ruta);
    fputs("t,componente,tipo,anterior,confirmado,paso,error\n",f);
    for(i=0;i<c->nreg;i++) {
        Registro *r=&c->reg[i];
        fprintf(f,"%.17g,%s,%d,%d,%d,%.17g,%.17g\n",r->t,r->id<0?"solver":c->comp[r->id].nombre,r->tipo,r->antes,r->despues,r->paso,r->error);
    }
    rc=ferror(f);
    if(fclose(f))rc=1;
    return rc?ks_error((ks_circuito*)c,"Error de escritura de bitácora: %s",ruta):0;
}
