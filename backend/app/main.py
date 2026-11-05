from fastapi import FastAPI

app = FastAPI(title="NEXOTECH API")

@app.get("/health")
def health():
    return {"status": "funcionando"}