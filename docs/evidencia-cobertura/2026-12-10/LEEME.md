# Cobertura de las pruebas automáticas

Medida el 10 de diciembre de 2026 sobre una copia del código del commit `b445c19` (la versión
0.1.59 con los cambios de las versiones 0.1.57 y 0.1.58), la misma versión que describe el
capítulo de Pruebas del informe.

- Herramienta: coverage.py 7.17.5, con medición de ramas.
- Pruebas: la suite completa del servicio, 827 pruebas, todas aprobadas, contra una base de
  pruebas local cuyo nombre termina en `_prueba` (nunca la de parra).
- Alcance: el código del servicio, `backend/src/krishna`. La interfaz no tiene pruebas
  automáticas.

Desde `backend`, con `KRISHNA_BD_PRUEBA_URL` apuntando a la base de pruebas:

```sh
coverage run --branch --source=src/krishna -m pytest
coverage report -m
```

`cobertura.txt` es la salida de `coverage report -m`: por archivo, las líneas (`Stmts`), las
que no se ejecutaron (`Miss`), las ramas (`Branch`), las decisiones con algún camino sin recorrer (`BrPart`), la
cobertura y los números de línea sin cubrir. El total, 91 %, suma líneas y ramas cubiertas:
(4 563 + 1 237) / (4 946 + 1 452) = 90,7 %. El informe lo desglosa por paquete y por módulo
en el anexo E.
