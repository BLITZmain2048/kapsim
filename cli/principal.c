#include "kapsim.h"
#include <stdio.h>
#include <string.h>
int main(int argc,char **argv) {
    ks_circuito *c;
    ks_opciones op;
    ks_resultado *r;
    ks_estadisticas s;
    char eventos[2048];
    if(argc!=5||strcmp(argv[1],"run")||strcmp(argv[3],"-o")) {
        fprintf(stderr,"Uso: kapsim run circuito.ksim -o salida.csv\n");
        return 2;
    }
    c=ks_crear();
    if(!c)return 1;
    if(ks_leer(c,argv[2],&op)||(r=ks_simular(c,&op))==NULL) {
        fprintf(stderr,"KAPSIM: %s\n",ks_ultimo_error(c));
        ks_destruir(c);
        return 1;
    }
    if(ks_escribir_csv(r,argv[4])) {
        fprintf(stderr,"No se pudo escribir CSV\n");
        ks_destruir(c);
        return 1;
    }
    if(snprintf(eventos,sizeof(eventos),"%s.eventos.csv",argv[4])>=(int)sizeof(eventos)||ks_escribir_eventos(c,eventos)) {
        ks_destruir(c);
        return 1;
    }
    ks_estadistica(c,&s);
    printf("Simulación terminada: %llu pasos, %llu rechazados, %llu eventos\n",(unsigned long long)s.pasos_aceptados,(unsigned long long)s.pasos_rechazados,(unsigned long long)s.eventos);
    ks_destruir(c);
    return 0;
}
