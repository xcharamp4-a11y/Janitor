import json
import httpx
from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

SUBDOMINIO = "integrate.api"
DOMINIO = "nvidia.com"
NVIDIA_URL = "https://" + SUBDOMINIO + "." + DOMINIO + "/v1/chat/completions"

@app.get("/")
async def root():
    return {"status": "NVIDIA NIM Proxy Running", "target": NVIDIA_URL}

@app.api_route("/v1/chat/completions", methods=["POST", "OPTIONS"])
@app.api_route("/chat/completions", methods=["POST", "OPTIONS"])
async def proxy_chat(request: Request):
    if request.method == "OPTIONS":
        return Response(
            status_code=200,
            headers={
                "Access-Control-Allow-Origin": "*",
                "Access-Control-Allow-Methods": "POST, OPTIONS",
                "Access-Control-Allow-Headers": "*",
            },
        )

    raw_body = await request.body()
    auth_header = request.headers.get("Authorization", "")

    try:
        data = json.loads(raw_body)
        # Asegura espacio suficiente para pensamiento + respuesta de rol
        if "max_tokens" not in data or data["max_tokens"] == 0 or data["max_tokens"] < 4096:
            data["max_tokens"] = 8192
        
        # Acorta el pensamiento interno en modelos Nemotron/reasoning
        if "reasoning_effort" not in data:
            data["reasoning_effort"] = "low"
            
        body = json.dumps(data).encode("utf-8")
    except Exception:
        body = raw_body

    headers = {
        "Authorization": auth_header,
        "Content-Type": "application/json",
    }

    client = httpx.AsyncClient(timeout=120.0)
    req = client.build_request("POST", NVIDIA_URL, content=body, headers=headers)
    r = await client.send(req, stream=True)

    async def stream_generator():
        try:
            async for chunk in r.aiter_bytes():
                yield chunk
        finally:
            await r.aclose()
            await client.aclose()

    return StreamingResponse(
        stream_generator(),
        status_code=r.status_code,
        media_type=r.headers.get("content-type", "application/json"),
        headers={"Access-Control-Allow-Origin": "*"},
    )
