# El servicio de KRISHNA: atiende pedidos por la red y responde con datos.

from fastapi import FastAPI

app = FastAPI(title="KRISHNA")


@app.get("/")
def estado():
    return {"sistema": "KRISHNA", "estado": "funcionando"}