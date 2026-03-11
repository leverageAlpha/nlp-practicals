from bs4 import BeautifulSoup
import re
htm_route = "./quijote.htm"
with open(htm_route, "r", encoding="utf-8") as f:
    contenido = f.read()
    soup = BeautifulSoup(contenido, "html.parser")


for p in soup.find_all("p", string = re.compile("ínsula Malindrania", re.I)):
    print(p.text[3:-3])
    print()
    print()

# Ejemplo: extraer todos los párrafos
# for p in soup.find_all('p'):
#     lista = list(p.text)
#     print(lista)
#     print()
#     print()

