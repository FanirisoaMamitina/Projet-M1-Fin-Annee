from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from app.api.v1.router import router
from app.core.config import settings

app = FastAPI(title="CvScan", description="Outil local d’aide à l’analyse humaine de CV; aucune décision ni recommandation de recrutement.", version="1.0.0")
origins = sorted({settings.frontend_origin, "http://localhost:3000", "http://127.0.0.1:3000"})
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$", allow_credentials=False, allow_methods=["GET","POST","PATCH","PUT","DELETE","OPTIONS"], allow_headers=["*"])
app.include_router(router, prefix="/api/v1")
@app.get("/health", tags=["health"], response_model=dict[str,str])
def health(): return {"status":"ok"}
@app.exception_handler(Exception)
async def consistent_errors(request: Request, exc: Exception):
    # Les erreurs HTTP/Pydantic restent celles de FastAPI, les erreurs inattendues gardent une enveloppe stable.
    from fastapi import HTTPException
    if isinstance(exc, HTTPException): return JSONResponse(status_code=exc.status_code, content={"error":{"code":"http_error","message":str(exc.detail)}})
    return JSONResponse(status_code=500, content={"detail":"Une erreur interne est survenue.","error":{"code":"internal_error","message":"Une erreur interne est survenue."}})

@app.exception_handler(RequestValidationError)
async def validation_errors(request: Request, exc: RequestValidationError):
    details=[{"loc":list(error.get("loc",[])),"msg":error.get("msg","Valeur invalide."),"type":error.get("type","validation_error")} for error in exc.errors()]
    # « detail » (texte lisible) est lu par l'interface ; « error » conserve l'enveloppe structurée.
    readable=" ; ".join(f"{'.'.join(str(x) for x in d['loc'][1:]) or 'données'} : {d['msg']}" for d in details) or "Les données fournies sont invalides."
    return JSONResponse(status_code=422,content={"detail":f"Les données fournies sont invalides — {readable}","error":{"code":"validation_error","message":"Les données fournies sont invalides.","details":details}})