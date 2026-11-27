"""Analizador aritmético propio: no usa eval, exec ni acceso a objetos Python."""
import re,math
from ..validacion import finito
TOKEN=re.compile(r"\s*(?:(\d+(?:\.\d*)?(?:[eE][+-]?\d+)?|\.\d+(?:[eE][+-]?\d+)?)|([A-Za-z][A-Za-z0-9_]*)|(\*\*|[+*/%^(),-]))")
FUNCIONES={n:getattr(math,n) for n in ('sqrt','sin','cos','exp','log')}
class Expresiones:
    """Resuelve variables escalares con detección de ciclos y límites de costo."""
    def __init__(self,variables=None):self.variables=dict(variables or {});self.cache={};self.pila=[]
    def variable(self,nombre):
        if nombre in ('pi','e'):return getattr(math,nombre)
        if nombre in self.cache:return self.cache[nombre]
        if nombre not in self.variables:raise ValueError('Variable desconocida: '+nombre)
        if nombre in self.pila:raise ValueError('Ciclo de variables: '+' -> '.join(self.pila+[nombre]))
        if len(self.pila)>=64:raise ValueError('Demasiadas dependencias de variables')
        self.pila.append(nombre)
        try:v=self.evaluar(self.variables[nombre]);self.cache[nombre]=v;return v
        finally:self.pila.pop()
    def evaluar(self,valor):
        if isinstance(valor,bool):raise ValueError('Un booleano no es un número')
        if isinstance(valor,(int,float)):
            if not finito(valor):raise ValueError('Número no finito o magnitud no representable en double')
            return float(valor)
        if not isinstance(valor,str) or len(valor)>4096:raise ValueError('Expresión inválida o demasiado larga')
        texto=valor.strip();tokens=[];i=0
        while i<len(texto):
            m=TOKEN.match(texto,i)
            if not m:raise ValueError('Símbolo no permitido en expresión, posición '+str(i))
            tokens.append(m.group(1) or m.group(2) or m.group(3));i=m.end()
        if not tokens:raise ValueError('Expresión vacía')
        pos=0;prof=0
        def tomar():
            nonlocal pos
            if pos>=len(tokens):raise ValueError('Expresión incompleta')
            q=tokens[pos];pos+=1;return q
        def primaria():
            nonlocal prof
            prof+=1
            if prof>64:raise ValueError('Expresión demasiado anidada')
            q=tomar()
            if q in ('+','-'):v=potencia();v=v if q=='+' else -v
            elif q=='(':
                v=suma()
                if tomar()!=')':raise ValueError('Falta cerrar paréntesis')
            elif re.fullmatch(r'[A-Za-z][A-Za-z0-9_]*',q):
                if pos<len(tokens) and tokens[pos]=='(':
                    if q not in FUNCIONES:raise ValueError('Función no permitida: '+q)
                    tomar();v=FUNCIONES[q](suma())
                    if tomar()!=')':raise ValueError('La función requiere un argumento')
                else:v=self.variable(q)
            else:
                try:v=float(q)
                except ValueError:raise ValueError('Operando inválido: '+q) from None
            prof-=1;return v
        def potencia():
            a=primaria()
            if pos<len(tokens) and tokens[pos] in ('**','^'):
                tomar();b=potencia()
                if abs(b)>64:raise ValueError('Exponente fuera de límite 64')
                a=a**b
            if isinstance(a,complex) or not math.isfinite(a):raise ValueError('Resultado no real o no finito')
            return a
        def producto():
            a=potencia()
            while pos<len(tokens) and tokens[pos] in ('*','/','%'):
                op=tomar();b=potencia();a=a*b if op=='*' else a/b if op=='/' else a%b
            return a
        def suma():
            a=producto()
            while pos<len(tokens) and tokens[pos] in ('+','-'):
                op=tomar();b=producto();a=a+b if op=='+' else a-b
            return a
        try:v=suma()
        except (OverflowError,ZeroDivisionError,RecursionError,ValueError) as e:raise ValueError('Expresión: '+str(e)) from None
        if pos!=len(tokens) or not math.isfinite(v):raise ValueError('Expresión no consumida o resultado no finito')
        return float(v)
