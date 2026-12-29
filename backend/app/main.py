from pathlib import Path
from datetime import datetime, timedelta, timezone
from typing import Optional
import os, hashlib, secrets, re, ast, operator
from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, Header
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from jose import jwt, JWTError
from pydantic import BaseModel
from sqlalchemy import create_engine, Column, Integer, String, DateTime, ForeignKey, Text
from sqlalchemy.orm import declarative_base, sessionmaker, Session
from pypdf import PdfReader
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / '.env')
DATA = ROOT / 'backend' / 'data'; DATA.mkdir(parents=True, exist_ok=True)
UPLOADS = DATA / 'uploads'; UPLOADS.mkdir(exist_ok=True)
DB_URL = os.getenv('DATABASE_URL', f"sqlite:///{(DATA/'nexora.db').as_posix()}")
engine = create_engine(DB_URL, connect_args={'check_same_thread': False} if DB_URL.startswith('sqlite') else {})
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
Base = declarative_base()
SECRET = os.getenv('SECRET_KEY', 'CHANGE-ME-BEFORE-DEPLOYMENT-' + secrets.token_hex(24))
ALGORITHM='HS256'; TOKEN_MINUTES=int(os.getenv('ACCESS_TOKEN_EXPIRE_MINUTES','720'))

class User(Base):
    __tablename__='users'
    id=Column(Integer, primary_key=True); name=Column(String(120)); email=Column(String(200), unique=True, index=True)
    password_hash=Column(String(300)); role=Column(String(30), index=True); company_id=Column(Integer, nullable=True, index=True)
class Document(Base):
    __tablename__='documents'
    id=Column(Integer, primary_key=True); filename=Column(String(255)); stored_name=Column(String(255)); company_id=Column(Integer, index=True)
    uploaded_by=Column(Integer); visibility=Column(String(30), default='company'); extracted_text=Column(Text, default='')
    created_at=Column(DateTime, default=datetime.utcnow)
class Audit(Base):
    __tablename__='audit_logs'
    id=Column(Integer, primary_key=True); actor_id=Column(Integer); company_id=Column(Integer, nullable=True, index=True); action=Column(String(100)); detail=Column(Text); created_at=Column(DateTime, default=datetime.utcnow)
Base.metadata.create_all(engine)

def db():
    s=SessionLocal()
    try: yield s
    finally: s.close()
def hash_password(p): return hashlib.pbkdf2_hmac('sha256', p.encode(), b'nexora-demo-salt-v1', 180000).hex()
def verify_password(p,h): return secrets.compare_digest(hash_password(p),h)
def token_for(u):
    now=datetime.now(timezone.utc)
    return jwt.encode({'sub':str(u.id),'role':u.role,'company_id':u.company_id,'iat':now,'exp':now+timedelta(minutes=TOKEN_MINUTES)}, SECRET, algorithm=ALGORITHM)
def current_user(authorization: Optional[str]=Header(None), s:Session=Depends(db)):
    if not authorization or not authorization.lower().startswith('bearer '): raise HTTPException(401,'Please sign in.')
    try: payload=jwt.decode(authorization.split(' ',1)[1],SECRET,algorithms=[ALGORITHM]); u=s.get(User,int(payload['sub']))
    except (JWTError,ValueError,KeyError): raise HTTPException(401,'Session expired. Sign in again.')
    if not u: raise HTTPException(401,'Account not found.')
    return u
def allow(*roles):
    def check(u:User=Depends(current_user)):
        if u.role not in roles: raise HTTPException(403,'Your portal role does not have permission for this action.')
        return u
    return check

def audit(s,u,action,detail):
    s.add(Audit(actor_id=u.id,company_id=u.company_id,action=action,detail=detail)); s.commit()
def seed():
    s=SessionLocal()
    # A demo tenant is created for demonstration; change passwords before any public deployment.
    accounts=[('NEXORA Platform Admin','admin@nexora.ai','Nexora@Admin2026','super_admin',None),
              ('Demo Company Owner','company@nexora.ai','Nexora@Company2026','company_admin',1),
              ('Demo Employee','employee@nexora.ai','Nexora@Employee2026','employee',1)]
    for name,email,pw,role,cid in accounts:
        if not s.query(User).filter_by(email=email).first(): s.add(User(name=name,email=email,password_hash=hash_password(pw),role=role,company_id=cid))
    s.commit()
    # bundled company onboarding guide is indexed once, and remains company-admin controlled
    if not s.query(Document).filter_by(filename='NEXORA_Employee_Onboarding_Guide.pdf').first():
        p=DATA/'NEXORA_Employee_Onboarding_Guide.pdf'
        if p.exists():
            try: text='\n'.join(x.extract_text() or '' for x in PdfReader(str(p)).pages)
            except Exception: text=''
            admin=s.query(User).filter_by(email='company@nexora.ai').first()
            s.add(Document(filename=p.name,stored_name=p.name,company_id=1,uploaded_by=admin.id,visibility='company',extracted_text=text)); s.commit()
    s.close()
seed()
app=FastAPI(title='NEXORA AI',version='2.0.0',description='Multi-tenant AI knowledge workspace with role-based portals')

class Login(BaseModel): email:str; password:str
class Ask(BaseModel): question:str
class AgentRequest(BaseModel): task:str
@app.get('/api/health')
def health(): return {'status':'ok','service':'NEXORA AI','version':'2.0.0'}
@app.post('/api/auth/login')
def login(data:Login,s:Session=Depends(db)):
    u=s.query(User).filter_by(email=data.email.lower().strip()).first()
    if not u or not verify_password(data.password,u.password_hash): raise HTTPException(401,'Incorrect email or password.')
    return {'access_token':token_for(u),'token_type':'bearer','user':{'id':u.id,'name':u.name,'email':u.email,'role':u.role,'company_id':u.company_id}}
@app.get('/api/auth/me')
def me(u:User=Depends(current_user)):
    return {'id':u.id,'name':u.name,'email':u.email,'role':u.role,'company_id':u.company_id}
@app.get('/api/dashboard')
def dashboard(u:User=Depends(current_user),s:Session=Depends(db)):
    q=s.query(Document)
    if u.role!='super_admin': q=q.filter(Document.company_id==u.company_id)
    docs=q.count()
    users=s.query(User).filter(User.company_id==u.company_id).count() if u.role!='super_admin' else s.query(User).count()
    return {'document_count':docs,'user_count':users,'role':u.role,'company':'NEXORA Demo Company' if u.company_id else 'Platform'}
@app.get('/api/documents')
def documents(u:User=Depends(current_user),s:Session=Depends(db)):
    q=s.query(Document)
    if u.role!='super_admin': q=q.filter(Document.company_id==u.company_id)
    return [{'id':d.id,'filename':d.filename,'visibility':d.visibility,'created_at':d.created_at.isoformat()} for d in q.order_by(Document.created_at.desc()).all()]
@app.post('/api/documents/upload')
def upload(file:UploadFile=File(...),u:User=Depends(allow('company_admin','super_admin')),s:Session=Depends(db)):
    if not file.filename.lower().endswith('.pdf'): raise HTTPException(400,'Only PDF files are supported.')
    content=file.file.read()
    if len(content)>15*1024*1024: raise HTTPException(413,'PDF must be smaller than 15 MB.')
    safe=re.sub(r'[^A-Za-z0-9._-]','_',Path(file.filename).name); stored=f'{u.company_id or 0}_{secrets.token_hex(5)}_{safe}'
    dest=UPLOADS/stored; dest.write_bytes(content)
    try: extracted='\n'.join(p.extract_text() or '' for p in PdfReader(str(dest)).pages)
    except Exception: dest.unlink(missing_ok=True); raise HTTPException(400,'Could not read this PDF.')
    d=Document(filename=file.filename,stored_name=stored,company_id=u.company_id or 1,uploaded_by=u.id,visibility='company',extracted_text=extracted)
    s.add(d); s.commit(); audit(s,u,'document.upload',file.filename)
    return {'message':'PDF added to official company knowledge.','document_id':d.id,'filename':d.filename}
@app.delete('/api/documents/{doc_id}')
def delete_document(doc_id:int,u:User=Depends(allow('company_admin','super_admin')),s:Session=Depends(db)):
    d=s.get(Document,doc_id)
    if not d or (u.role!='super_admin' and d.company_id!=u.company_id): raise HTTPException(404,'Document not found.')
    (UPLOADS/d.stored_name).unlink(missing_ok=True); s.delete(d); s.commit(); audit(s,u,'document.delete',d.filename)
    return {'message':'Document removed.'}
@app.post('/api/chat/ask')
def ask(data:Ask,u:User=Depends(current_user),s:Session=Depends(db)):
    q=data.question.strip()
    if not q: raise HTTPException(400,'Enter a question.')
    docs=s.query(Document)
    if u.role!='super_admin': docs=docs.filter(Document.company_id==u.company_id)
    terms=[x.lower() for x in re.findall(r'[A-Za-z0-9]{3,}',q)]
    matches=[]
    for d in docs.all():
        text=d.extracted_text or ''; score=sum(text.lower().count(t) for t in terms)
        if score: matches.append((score,d))
    matches.sort(key=lambda x:x[0],reverse=True)
    if not matches: answer='I could not find a matching answer in the documents you are authorized to access. Please try different keywords or ask your Company Admin to add the relevant policy.'; sources=[]
    else:
        d=matches[0][1]; chunks=[x.strip() for x in re.split(r'(?<=[.!?])\s+|\n+',d.extracted_text) if x.strip()]
        selected=[x for x in chunks if any(t in x.lower() for t in terms)][:5]
        answer='Here is what I found in your authorized company knowledge:\n\n'+'\n'.join('• '+x[:650] for x in selected) if selected else 'I found the document, but could not isolate a clear answer. Please refine your question.'
        sources=[d.filename]
    return {'answer':answer,'sources':sources,'mode':'document-grounded keyword retrieval','notice':'Answers are limited to documents in your organization. Verify important policy decisions with your administrator.'}
@app.post('/api/agent/run')
def agent(data:AgentRequest,u:User=Depends(current_user)):
    # deliberately limited safe calculator demo; no shell, filesystem, or arbitrary code execution.
    m=re.search(r'(?:calculate\s+)?([0-9.() +*/%-]+)',data.task,re.I)
    if m:
        expr=m.group(1).strip()
        try:
            tree=ast.parse(expr,mode='eval')
            ops={ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.Div:operator.truediv,ast.Mod:operator.mod,ast.USub:operator.neg,ast.UAdd:operator.pos}
            def ev(n):
                if isinstance(n,ast.Expression): return ev(n.body)
                if isinstance(n,ast.Constant) and isinstance(n.value,(int,float)): return n.value
                if isinstance(n,ast.BinOp) and type(n.op) in ops: return ops[type(n.op)](ev(n.left),ev(n.right))
                if isinstance(n,ast.UnaryOp) and type(n.op) in ops: return ops[type(n.op)](ev(n.operand))
                raise ValueError()
            result=ev(tree); return {'result':f'Result: {result}','tool':'safe_calculator'}
        except Exception: pass
    return {'result':'I can currently run the safe calculator demo. Document search is available in Knowledge Chat. Additional approved business tools can be connected in a later release.','tool':'assistant_fallback'}
@app.get('/api/admin/users')
def users(u:User=Depends(allow('company_admin','super_admin')),s:Session=Depends(db)):
    q=s.query(User)
    if u.role!='super_admin': q=q.filter(User.company_id==u.company_id)
    return [{'id':x.id,'name':x.name,'email':x.email,'role':x.role} for x in q.all()]
@app.get('/api/admin/audit')
def audit_logs(u:User=Depends(allow('company_admin','super_admin')),s:Session=Depends(db)):
    q=s.query(Audit)
    if u.role!='super_admin': q=q.filter(Audit.company_id==u.company_id)
    logs=q.order_by(Audit.created_at.desc()).limit(100).all()
    return [{'action':x.action,'detail':x.detail,'at':x.created_at.isoformat(),'actor_id':x.actor_id} for x in logs]
@app.get('/')
def home(): return FileResponse(ROOT/'frontend'/'index.html')
app.mount('/assets',StaticFiles(directory=ROOT/'frontend'/'assets'),name='assets')
