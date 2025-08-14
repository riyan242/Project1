from typing import Optional, List
from fastapi import FastAPI, HTTPException, Query
from sqlmodel import SQLModel, Field, create_engine, Session, select
from pydantic import BaseModel
from statistics import mean

app = FastAPI(title="Trading Journal API", version="0.1.0")

class Trade(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    symbol: str
    direction: str  # 'long' or 'short'
    size: float
    entry: float
    exit: float
    stop: Optional[float] = None
    take_profit: Optional[float] = None
    notes: Optional[str] = None
    pnl: Optional[float] = None

DATABASE_URL = "sqlite:///./trades.db"
engine = create_engine(DATABASE_URL, echo=False)

def init_db():
    SQLModel.metadata.create_all(engine)

@app.on_event("startup")
def on_startup():
    init_db()

class TradeIn(BaseModel):
    symbol: str
    direction: str
    size: float
    entry: float
    exit: float
    stop: float | None = None
    take_profit: float | None = None
    notes: str | None = None

@app.post("/trades", response_model=Trade)
def add_trade(payload: TradeIn):
    if payload.direction not in {"long", "short"}:
        raise HTTPException(status_code=400, detail="direction must be 'long' or 'short'")
    pnl = (payload.exit - payload.entry) * payload.size
    if payload.direction == "short":
        pnl = (payload.entry - payload.exit) * payload.size
    trade = Trade(**payload.model_dump(), pnl=pnl)
    with Session(engine) as session:
        session.add(trade)
        session.commit()
        session.refresh(trade)
        return trade

@app.get("/trades", response_model=List[Trade])
def list_trades(symbol: str | None = Query(default=None)):
    with Session(engine) as session:
        stmt = select(Trade)
        if symbol:
            stmt = stmt.where(Trade.symbol == symbol.upper())
        return session.exec(stmt).all()

@app.get("/stats")
def stats():
    with Session(engine) as session:
        trades = session.exec(select(Trade)).all()
        if not trades:
            return {"count": 0, "win_rate": 0, "avg_pnl": 0}
        wins = [t for t in trades if (t.pnl or 0) > 0]
        from statistics import mean
        win_rate = round(len(wins) / len(trades) * 100, 2)
        avg_pnl = round(mean([t.pnl or 0 for t in trades]), 2)
        return {"count": len(trades), "win_rate": win_rate, "avg_pnl": avg_pnl}
