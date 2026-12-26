import io, zipfile
from xml.etree import ElementTree
from fastapi import APIRouter, Depends, HTTPException, UploadFile
from pypdf import PdfReader
from .. import providers, services
from ..db import KnowledgeChunk, KnowledgeDocument
from ..deps import chunks, get_db
from ..security import admin_user, audit, current_user

router = APIRouter()

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"

def docx_text(data):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        if z.getinfo("word/document.xml").file_size > 5_000_000: raise ValueError("too large")
        xml = z.read("word/document.xml")
    if b"<!DOCTYPE" in xml: raise ValueError("unexpected DTD")
    paragraphs = ("".join(t.text or "" for t in p.iter(W + "t")) for p in ElementTree.fromstring(xml).iter(W + "p"))
    return "\n\n".join(p for p in paragraphs if p.strip())

@router.post("/api/knowledge/upload", status_code=201)
def upload(file: UploadFile, db=Depends(get_db), user=Depends(admin_user)):
    name = (file.filename or "").replace("\\", "/").split("/")[-1][:200]
    if not name.lower().endswith((".txt", ".pdf", ".docx")): raise HTTPException(415, "Only .txt, .pdf or .docx files")
    data = file.file.read(1_000_001)
    if len(data) > 1_000_000: raise HTTPException(413, "Max 1 MB")
    try:
        if name.lower().endswith(".pdf"):
            text = "\n\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(data)).pages)
        elif name.lower().endswith(".docx"): text = docx_text(data)
        else: text = data.decode("utf-8")
    except Exception: raise HTTPException(422, "Could not read file")
    text = text.replace("\x00", "")
    parts = [p.strip()[i:i + 600] for p in text.split("\n\n") for i in range(0, len(p.strip()), 600)]
    if not parts: raise HTTPException(422, "Empty file")
    doc = KnowledgeDocument(org_id=user.org_id, name=name, chunks=[KnowledgeChunk(text=p, embedding=v) for p, v in zip(parts, providers.embed(parts))])
    db.add(doc); audit(db, user, "document uploaded", name); db.commit()
    return {"id": doc.id, "name": name, "chunks": len(parts)}

@router.get("/api/knowledge")
def documents(db=Depends(get_db), user=Depends(current_user)):
    return [{"id": d.id, "name": d.name, "chunks": len(d.chunks), "added": d.created_at} for d in db.query(KnowledgeDocument).filter_by(org_id=user.org_id)]

@router.get("/api/knowledge/{document_id}")
def preview(document_id: int, db=Depends(get_db), user=Depends(current_user)):
    doc = db.get(KnowledgeDocument, document_id)
    if not doc or doc.org_id != user.org_id: raise HTTPException(404, "Document not found")
    return {"id": doc.id, "name": doc.name, "passages": [{"id": c.id, "text": c.text} for c in doc.chunks]}

@router.post("/api/knowledge/search")
def search(query: str, db=Depends(get_db), user=Depends(current_user)):
    return services.retrieve(query, chunks(db, user.org_id))

@router.delete("/api/knowledge/{document_id}", status_code=204)
def remove(document_id: int, db=Depends(get_db), user=Depends(admin_user)):
    doc = db.get(KnowledgeDocument, document_id)
    if not doc or doc.org_id != user.org_id: raise HTTPException(404, "Document not found")
    for chunk in list(doc.chunks): db.delete(chunk)
    db.flush(); audit(db, user, "document deleted", doc.name); db.delete(doc); db.commit()
