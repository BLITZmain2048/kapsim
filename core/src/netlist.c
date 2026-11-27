#include "interno.h"
#include <errno.h>
typedef struct {
    const char *s;
    int tipo,np;
}
Tipo;
static const Tipo tipos[]= {
    {
        "R",KS_R,2
    }, {
        "C",KS_C,2
    }, {
        "L",KS_L,2
    }, {
        "V",KS_V,2
    }, {
        "I",KS_I,2
    }, {
        "transformador",KS_TRANSFORMADOR,4
    }, {
        "interruptor",KS_INTERRUPTOR,2
    }, {
        "diodo",KS_DIODO,2
    }, {
        "shockley",KS_SHOCKLEY,2
    }, {
        "scr",KS_SCR,2
    }, {
        "inercia",KS_INERCIA,2
    }, {
        "friccion",KS_FRICCION,2
    }, {
        "par",KS_PAR,2
    }, {
        "velocidad",KS_VELOCIDAD,2
    }, {
        "eje",KS_EJE,2
    }, {
        "amperimetro",KS_AMPERIMETRO,2
    }, {
        "voltimetro",KS_VOLTIMETRO,2
    }, {
        "sensor_velocidad",KS_SENSOR_VELOCIDAD,2
    }, {
        "sensor_angulo",KS_SENSOR_ANGULO,2
    }, {
        "constante",KS_CONSTANTE,0
    }, {
        "ganancia",KS_GANANCIA,0
    }, {
        "suma",KS_SUMA,0
    }, {
        "producto",KS_PRODUCTO,0
    }, {
        "integrador",KS_INTEGRADOR,0
    }, {
        "transferencia",KS_TRANSFERENCIA,0
    }, {
        "saturacion",KS_SATURACION,0
    }, {
        "comparador",KS_COMPARADOR,0
    }, {
        "pi",KS_PI,0
    }, {
        "integrador_discreto",KS_INTEGRADOR_DISCRETO,0
    }, {
        "transferencia_discreta",KS_TRANSFERENCIA_DISCRETA,0
    }, {
        "zoh",KS_ZOH,0
    }, {
        "retardo",KS_RETARDO,0
    }, {
        "pwm",KS_PWM,0
    }, {
        "tiempo_muerto",KS_TIEMPO_MUERTO,0
    }, {
        "mosfet",KS_INTERRUPTOR,2
    }, {
        "igbt",KS_CANAL_IGBT,2
    }, {
        "clarke",KS_CLARKE,0
    }, {
        "park",KS_PARK,0
    }, {
        "inversa_park",KS_INVERSA_PARK,0
    }, {
        "modulador_trifasico",KS_MODULADOR_TRIFASICO,0
    }, {
        "pll",KS_PLL,0
    }, {
        "igbt_canal",KS_CANAL_IGBT,2
    }
};
static int unidad(const char *s) {
    const char *u[]= {
        "V","A","ohm","F","H","s","Hz","rad","rad/s","Nm","kgm2","Nms/rad","Nm/rad","S","K","Vs","Wb","V/(rad/s)","Nms2/rad2",NULL
    };
    int i;
    for(i=0;u[i];i++)if(!strcmp(s,u[i]))return 1;
    return 0;
}
static int numero(const char *s,double *v) {
    char *end;
    double factor=1;
    errno=0;
    *v=strtod(s,&end);
    if(end==s||errno||!isfinite(*v))return -1;
    if(!*end)return 0;
    if(!unidad(end)) {
        switch(*end++) {
            case 'p':
            factor=1e-12;
            break;
            case 'n':
            factor=1e-9;
            break;
            case 'u':
            factor=1e-6;
            break;
            case 'm':
            factor=1e-3;
            break;
            case 'k':
            factor=1e3;
            break;
            case 'M':
            factor=1e6;
            break;
            case 'G':
            factor=1e9;
            break;
            default:
            return -1;
        }
        if(!unidad(end))return -1;
    }
    *v*=factor;
    return isfinite(*v)?0:-1;
}
static int lista(char *s,double **valores,int *n) {
    char *p=s,*q;
    size_t cantidad=1,k=0;
    double *v;
    for(q=s;*q;q++)if(*q==',')cantidad++;
    if(cantidad>INT_MAX||cantidad>SIZE_MAX/sizeof(double))return -1;
    v=malloc(cantidad*sizeof(double));
    if(!v)return -1;
    do {
        q=strchr(p,',');
        if(q)*q=0;
        if(numero(p,&v[k++])) {
            free(v);
            return -1;
        }
        p=q?q+1:NULL;
    }
    while(p);
    free(*valores);
    *valores=v;
    *n=(int)cantidad;
    return 0;
}
/* §I.2 / §II.1: valida la dimensión cuando el parámetro tiene una unidad
 * física fija. Sin sufijo se interpreta SI; no se convierte pico/RMS. */
static int dimension(const char *texto,const char *esperada) {
    char *fin;
    if(!esperada)return 0;
    (void)strtod(texto,&fin);
    if(!*fin)return 0;
    if(!unidad(fin))fin++;
    return strcmp(fin,esperada)?-1:0;
}
static const char *unidad_parametro(const ks_config *c,const char *key) {
    int t=c->tipo;
    if(!strcmp(key,"ts")||!strcmp(key,"origen")||!strcmp(key,"t0")||!strcmp(key,"tiempo"))return "s";
    if(!strcmp(key,"ron")||!strcmp(key,"rs"))return "ohm";
    if(!strcmp(key,"goff"))return "S";
    if(!strcmp(key,"vf")||!strcmp(key,"vt"))return "V";
    if(!strcmp(key,"is"))return "A";
    if(!strcmp(key,"vdc"))return "V";
    if(!strcmp(key,"angulo"))return "rad";
    if(!strcmp(key,"frecuencia"))return "Hz";
    if(!strcmp(key,"fase")||!strcmp(key,"theta0"))return "rad";
    if(t==KS_EJE&&!strcmp(key,"k"))return "Nm/rad";
    if(t==KS_EJE&&!strcmp(key,"c"))return "Nms/rad";
    if(!strcmp(key,"ic")) {
        if(t==KS_C)return "V";
        if(t==KS_L)return "A";
        if(t==KS_INERCIA)return "rad/s";
        if(t==KS_SENSOR_ANGULO)return "rad";
    }
    if(!strcmp(key,"valor")||!strcmp(key,"antes")||!strcmp(key,"despues")||!strcmp(key,"amplitud")||!strcmp(key,"offset")) {
        switch(t) {
            case KS_R:
            return "ohm";
            case KS_C:
            return "F";
            case KS_L:
            return "H";
            case KS_V:
            return "V";
            case KS_I:
            return "A";
            case KS_INERCIA:
            return "kgm2";
            case KS_FRICCION:
            return "Nms/rad";
            case KS_PAR:
            return "Nm";
            case KS_VELOCIDAD:
            return "rad/s";
            default:
            return NULL;
        }
    }
    return NULL;
}
static int parametro(ks_config *c,char *key,char *val,double **a,double **b) {
    double v;
    int p=-1;
    if(!strcmp(key,"onda")) {
        if(!strcmp(val,"dc"))c->onda=KS_DC;
        else if(!strcmp(val,"seno_pico"))c->onda=KS_SENO_PICO;
        else if(!strcmp(val,"seno_rms"))c->onda=KS_SENO_RMS;
        else if(!strcmp(val,"escalon"))c->onda=KS_ESCALON;
        else if(!strcmp(val,"pwl"))c->onda=KS_PWL;
        else return -1;
        return 0;
    }
    if(!strcmp(key,"a"))return lista(val,a,&c->na);
    if(!strcmp(key,"b"))return lista(val,b,&c->nb);
    if(numero(val,&v)||dimension(val,unidad_parametro(c,key)))return -1;
    if(!strcmp(key,"ts")) {
        c->periodo=v;
        return 0;
    }
    if(!strcmp(key,"origen")) {
        c->origen=v;
        return 0;
    }
    if(!strcmp(key,"valor")||!strcmp(key,"antes")||!strcmp(key,"amplitud")||!strcmp(key,"ron")||!strcmp(key,"n")||!strcmp(key,"kp")||!strcmp(key,"k")||!strcmp(key,"min")||!strcmp(key,"centrado")||!strcmp(key,"muestras")||!strcmp(key,"is")||!strcmp(key,"tiempo"))p=0;
    if(!strcmp(key,"ic"))p=c->tipo==KS_INTEGRADOR||c->tipo==KS_INTEGRADOR_DISCRETO||c->tipo==KS_SENSOR_ANGULO?0:1;
    if(!strcmp(key,"despues")||!strcmp(key,"frecuencia")||!strcmp(key,"goff")||!strcmp(key,"ki")||!strcmp(key,"max")||!strcmp(key,"c")||!strcmp(key,"metodo_discreto"))p=1;
    if(!strcmp(key,"t0")||!strcmp(key,"fase")||!strcmp(key,"vf")||!strcmp(key,"kaw")||!strcmp(key,"vt")||!strcmp(key,"theta0"))p=2;
    if(!strcmp(key,"offset")||!strcmp(key,"rs"))p=3;
    if(!strcmp(key,"min")&&c->tipo==KS_PI)p=3;
    if(!strcmp(key,"max")&&c->tipo==KS_PI)p=4;
    if(!strcmp(key,"ic")&&c->tipo==KS_PI)p=5;
    if(!strcmp(key,"n")&&c->tipo==KS_SHOCKLEY)p=1;
    if(key[0]=='p'&&key[1]>='0'&&key[1]<='9') {
        char *end;
        long k=strtol(key+1,&end,10);
        if(!*end&&k<16)p=(int)k;
    }
    if(!strcmp(key,"indice"))p=0;
    if(!strcmp(key,"vdc")||!strcmp(key,"angulo"))p=1;
    if(p<0)return -1;
    c->p[p]=v;
    return 0;
}
/* Extensiones declarativas de fase 4A: sólo datos, sin callbacks ejecutables. */
static int especial(ks_circuito *c,char **tok,int nt) {
    int rc=-1,i,nn=0,nd=0,ne=0,nk=0,nb=0,ni=0,*ns=NULL,*dom=NULL,*dif=NULL;
    double *e=NULL,*k=NULL,*b=NULL,*d=NULL,*ic=NULL;
    if(!strcmp(tok[0],"ventilador")||!strcmp(tok[0],"coulomb")) {
        double coef=0,eps=.01;
        if(nt<4)return -1;
        for(i=4;i<nt;i++) {
            char *v=strchr(tok[i],'=');double x;
            if(!v)return -1;
            *v++=0;
            if(numero(v,&x))return -1;
            if(!strcmp(tok[i],"k"))coef=x;
            else if(!strcmp(tok[i],"epsilon"))eps=x;
            else return -1;
        }
        return ks_carga_rotacional(c,tok[1],ks_buscar_nodo(c,tok[2]),ks_buscar_nodo(c,tok[3]),!strcmp(tok[0],"coulomb"),coef,eps);
    }
    if(!strcmp(tok[0],"reductor")) {
        int nodos[4];double relacion;
        if(nt!=7||strncmp(tok[6],"relacion=",9)||numero(tok[6]+9,&relacion))return -1;
        for(i=0;i<4;i++)nodos[i]=ks_buscar_nodo(c,tok[i+2]);
        return ks_reductor(c,tok[1],nodos,relacion);
    }
    for(i=2;i<nt;i++) {
        char *v=strchr(tok[i],'=');
        if(!v)goto fin;
        *v++=0;
        if(!strcmp(tok[i],"nodos")) {
            char *a=v,*coma;int j=1;
            if(ns)goto fin;
            for(char *p=v;*p;p++)if(*p==',')j++;
            ns=calloc((size_t)j,sizeof(int));dom=calloc((size_t)j,sizeof(int));
            if(!ns||!dom)goto fin;
            do {
                coma=strchr(a,',');if(coma)*coma=0;
                ns[nn]=ks_buscar_nodo(c,a);if(ns[nn]<0)goto fin;
                dom[nn]=c->nodos[ns[nn]].dominio;nn++;a=coma?coma+1:NULL;
            }while(a);
        }
        else if(!strcmp(tok[i],"E")){if(lista(v,&e,&ne))goto fin;}
        else if(!strcmp(tok[i],"K")){if(lista(v,&k,&nk))goto fin;}
        else if(!strcmp(tok[i],"b")){if(lista(v,&b,&nb))goto fin;}
        else if(!strcmp(tok[i],"diferenciales")){if(lista(v,&d,&nd))goto fin;}
        else if(!strcmp(tok[i],"ic")){if(lista(v,&ic,&ni))goto fin;}
        else goto fin;
    }
    if(!nn||nd>INT_MAX-nn||nn+nd>INT_MAX/(nn+nd)||ne!=(nn+nd)*(nn+nd)||nk!=ne||nb!=nn+nd||(ni&&ni!=nd))goto fin;
    dif=calloc(MAXIMO(nd,1),sizeof(int));if(!dif)goto fin;
    if(!ic){ic=calloc(MAXIMO(nd,1),sizeof(double));if(!ic)goto fin;}
    for(i=0;i<nd;i++){if(d[i]!=0&&d[i]!=1)goto fin;dif[i]=(int)d[i];}
    {
        ks_modelo_dinamico m={0};m.tamano=sizeof(m);m.puertos=nn;m.internas=nd;
        m.dominios=dom;m.diferenciales=dif;m.iniciales=ic;m.E=e;m.K=k;m.b=b;
        rc=ks_agregar_modelo_dinamico(c,tok[1],ns,&m)<0?-1:0;
    }
fin:
    free(ns);free(dom);free(dif);free(e);free(k);free(b);free(d);free(ic);return rc;
}

static int opcion(ks_opciones *p,char *k,char *s) {
    double v;
    if(!strcmp(k,"metodo")) {
        if(!strcmp(s,"trapezoidal"))p->metodo=0;
        else if(!strcmp(s,"euler"))p->metodo=1;
        else return -1;
        return 0;
    }
    if(numero(s,&v))return -1;
    if((!strcmp(k,"paso_max")||!strcmp(k,"paso_min")||!strcmp(k,"final")||!strcmp(k,"evento_tol"))&&dimension(s,"s"))return -1;
    if((!strcmp(k,"adaptativo")||!strcmp(k,"cache"))&&(v<0||v>64||floor(v)!=v))return -1;
    if(!strcmp(k,"adaptativo"))p->adaptativo=(int)v;
    else if(!strcmp(k,"rtol"))p->rtol=v;
    else if(!strcmp(k,"atol_v"))p->atol_potencial=v;
    else if(!strcmp(k,"atol_i"))p->atol_flujo=v;
    else if(!strcmp(k,"atol_x"))p->atol_estado=v;
    else if(!strcmp(k,"paso_max"))p->paso_max=v;
    else if(!strcmp(k,"paso_min"))p->paso_min=v;
    else if(!strcmp(k,"final"))p->tiempo_final=v;
    else if(!strcmp(k,"evento_tol"))p->tolerancia_evento=v;
    else if(!strcmp(k,"cache"))p->cache_max=(int)v;
    else return -1;
    return 0;
}
static int buscar_destino(ks_circuito *c,const char *s) {
    char nombre[KS_NOMBRE];
    int id=ks_buscar_componente(c,s);
    if(id>=0)return id;
    if(strlen(s)>KS_NOMBRE-20)return -1;
    snprintf(nombre,sizeof(nombre),"%s.canal",s);
    return ks_buscar_componente(c,nombre);
}
/* C99 no proporciona getline: lectura dinámica propia, sin cota de línea. */ static int leer_linea(FILE *f,char **linea,size_t *cap) {
    size_t n=0;
    int ch;
    while((ch=fgetc(f))!=EOF) {
        if(ch==0)return -1;
        if(ks_reservar((void**)linea,cap,n+2,sizeof(char)))return -1;
        (*linea)[n++]=(char)ch;
        if(ch=='\n')break;
    }
    if(!n)return 0;
    (*linea)[n]=0;
    return 1;
}
int ks_leer(ks_circuito *c,const char *ruta,ks_opciones *op) {
    typedef struct {
        char src[KS_NOMBRE],dst[KS_NOMBRE];
        int puerto;
    }
    Enlace;
    FILE *f;
    char *linea=NULL,**tok=NULL,*p,*coment;
    double *aa=NULL,*bb=NULL;
    Enlace *enlaces=NULL;
    size_t cap_linea=0,cap_tok=0,cap_enlaces=0;
    int ln=0,nt,i,j,version=0,rc=0,leida,ne=0;
    if(!c||!ruta||!op)return ks_error(c,"Puntero nulo al leer netlist");
    f=fopen(ruta,"r");
    if(!f)return ks_error(c,"No se puede abrir %s",ruta);
    ks_opciones_defecto(op);
    while((leida=leer_linea(f,&linea,&cap_linea))>0) {
        ln++;
        coment=strchr(linea,'#');
        if(coment)*coment=0;
        nt=0;
        p=strtok(linea," \t\r\n");
        while(p) {
            if(nt==INT_MAX||ks_reservar((void**)&tok,&cap_tok,(size_t)nt+1,sizeof(char*))) {
                rc=-1;
                goto fin;
            }
            tok[nt++]=p;
            p=strtok(NULL," \t\r\n");
        }
        if(!nt)continue;
        if(!version) {
            if(nt!=2||strcmp(tok[0],"ksim")||strcmp(tok[1],"1")) {
                rc=-1;
                break;
            }
            version=1;
            continue;
        }
        if(!strcmp(tok[0],"nodo")) {
            int dom;
            if(nt<3||nt>4) {
                rc=-1;
                break;
            }
            dom=!strcmp(tok[2],"electrico")?0:!strcmp(tok[2],"rotacional")?1:2;
            if(nt==4&&strcmp(tok[3],"referencia")) {
                rc=-1;
                break;
            }
            if(ks_nodo(c,tok[1],dom,nt==4)<0) {
                rc=-2;
                break;
            }
            continue;
        }
        if(!strcmp(tok[0],"solver")) {
            for(i=1;i<nt;i++) {
                p=strchr(tok[i],'=');
                if(!p) {
                    rc=-1;
                    break;
                }
                *p++=0;
                if(opcion(op,tok[i],p)) {
                    rc=-1;
                    break;
                }
            }
            if(rc)break;
            continue;
        }
        if(!strcmp(tok[0],"salida")) {
            for(i=1;i<nt;i++)if(ks_salida(c,tok[i]))rc=-2;
            if(rc)break;
            continue;
        }
        if(!strcmp(tok[0],"conectar")) {
            double v;
            if(nt!=4||strlen(tok[1])>=KS_NOMBRE||strlen(tok[2])>=KS_NOMBRE||numero(tok[3],&v)||v<0||v>7||floor(v)!=v) {
                rc=-1;
                break;
            }
            if(ne==INT_MAX||ks_reservar((void**)&enlaces,&cap_enlaces,(size_t)ne+1,sizeof(Enlace))) {
                rc=-1;
                break;
            }
            strcpy(enlaces[ne].src,tok[1]);
            strcpy(enlaces[ne].dst,tok[2]);
            enlaces[ne++].puerto=(int)v;
            continue;
        }
        if(!strcmp(tok[0],"acoplar")) {
            double v;
            if(nt!=4||numero(tok[3],&v)||ks_acoplar(c,ks_buscar_componente(c,tok[1]),ks_buscar_componente(c,tok[2]),v)) {
                rc=-2;
                break;
            }
            continue;
        }
        if(!strcmp(tok[0],"ventilador")||!strcmp(tok[0],"coulomb")||!strcmp(tok[0],"reductor")||!strcmp(tok[0],"externo")) {
            if(nt<2||especial(c,tok,nt)<0){rc=-2;break;}continue;
        }
        for(j=0;j<(int)(sizeof(tipos)/sizeof(tipos[0]));j++)if(!strcmp(tok[0],tipos[j].s))break;
        if(j==(int)(sizeof(tipos)/sizeof(tipos[0]))||nt<2+tipos[j].np) {
            rc=-1;
            break;
        }
        {
            ks_config q;
            ks_configurar(&q,tipos[j].tipo);
            for(i=0;i<tipos[j].np;i++)q.nodos[i]=ks_buscar_nodo(c,tok[i+2]);
            for(i=2+tipos[j].np;i<nt;i++) {
                p=strchr(tok[i],'=');
                if(!p) {
                    rc=-1;
                    break;
                }
                *p++=0;
                if(parametro(&q,tok[i],p,&aa,&bb)) {
                    rc=-1;
                    break;
                }
            }
            if(rc)break;
            if(!strcmp(tok[0],"mosfet")||!strcmp(tok[0],"igbt")) {
                char nombre[KS_NOMBRE];
                int aux=q.nodos[0];
                if(strlen(tok[1])>KS_NOMBRE-20) {
                    rc=-1;
                    break;
                }
                snprintf(nombre,sizeof(nombre),"%s.canal",tok[1]);
                if(ks_agregar_dinamico(c,nombre,&q,aa,q.na,bb,q.nb)<0) {
                    rc=-2;
                    break;
                }
                q.tipo=KS_DIODO;
                q.nodos[0]=q.nodos[1];
                q.nodos[1]=aux;
                for(i=0;i<8;i++)q.entradas[i]=-1;
                snprintf(nombre,sizeof(nombre),"%s.diodo",tok[1]);
                if(ks_agregar_dinamico(c,nombre,&q,aa,q.na,bb,q.nb)<0) {
                    rc=-2;
                    break;
                }
            }
            else if(ks_agregar_dinamico(c,tok[1],&q,aa,q.na,bb,q.nb)<0) {
                rc=-2;
                break;
            }
        }
        free(aa);
        free(bb);
        aa=bb=NULL;
    }
    if(leida<0||ferror(f)||!version)rc=-1;
    fin:free(linea);
    free(tok);
    free(aa);
    free(bb);
    fclose(f);
    if(rc) {
        char detalle[2048];
        strcpy(detalle,c->error);
        free(enlaces);
        return ks_error(c,"%s:%d: %s",ruta,ln,rc==-2?detalle:"Sintaxis, parámetro, unidad o memoria inválidos");
    }
    for(i=0;i<ne;i++)if(ks_conectar(c,buscar_destino(c,enlaces[i].dst),enlaces[i].puerto,ks_buscar_componente(c,enlaces[i].src))) {
        free(enlaces);
        return -1;
    }
    free(enlaces);
    return 0;
}
