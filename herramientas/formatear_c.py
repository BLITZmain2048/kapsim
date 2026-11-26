"""Formato conservador de C: separa sentencias sin alterar tokens ni macros."""
from pathlib import Path

def formatear(texto):
    lineas=[]
    trozo=''
    nivel=0
    parentesis=0
    i=0
    def emitir():
        nonlocal trozo
        if trozo.strip():
            lineas.append('    '*nivel+trozo.strip())
        trozo=''
    while i<len(texto):
        ch=texto[i]
        if ch=='#' and not trozo.strip():
            fin=texto.find('\n',i)
            if fin<0:fin=len(texto)
            lineas.append(texto[i:fin].rstrip())
            i=fin+1
            continue
        if texto.startswith('//',i):
            fin=texto.find('\n',i)
            if fin<0:fin=len(texto)
            trozo+=texto[i:fin]
            emitir();i=fin+1;continue
        if texto.startswith('/*',i):
            fin=texto.find('*/',i)+2
            if fin==1:raise ValueError('Comentario sin cierre')
            trozo+=texto[i:fin]+' '
            if '\n' in texto[i:fin]:emitir()
            i=fin;continue
        if ch in ('"',"'"):
            fin=i+1
            while fin<len(texto):
                if texto[fin]=='\\':fin+=2;continue
                if texto[fin]==ch:fin+=1;break
                fin+=1
            trozo+=texto[i:fin];i=fin;continue
        if ch in ' \r\n\t':
            if trozo and not trozo.endswith(' '):trozo+=' '
        elif ch=='(':
            parentesis+=1;trozo+=ch
        elif ch==')':
            parentesis-=1;trozo+=ch
        elif ch=='{':
            trozo=trozo.rstrip()+' {';emitir();nivel+=1
        elif ch=='}':
            emitir();nivel-=1;trozo='}'
            siguiente=texto[i+1:].lstrip()
            if not siguiente.startswith((';',',',')')):emitir()
        elif ch==';' and parentesis==0:
            trozo+=ch;emitir()
        elif ch==':' and trozo.strip().startswith(('case ','default')):
            trozo+=ch;emitir()
        else:trozo+=ch
        i+=1
    emitir()
    return '\n'.join(lineas)+'\n'

if __name__=='__main__':
    raiz=Path(__file__).resolve().parents[1]
    archivos=[*raiz.glob('core/src/*.c'),*raiz.glob('core/src/*.h'),*raiz.glob('core/include/*.h'),*raiz.glob('cli/*.c'),*raiz.glob('tests/*.c')]
    for archivo in archivos:
        archivo.write_text(formatear(archivo.read_text(encoding='utf-8')),encoding='utf-8')
