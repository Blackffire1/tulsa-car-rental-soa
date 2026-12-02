from fastapi import FastAPI, Query, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta
from dotenv import load_dotenv
import os
import math
import random

# Load environment variables from local .env file (never committed to GitHub)
load_dotenv()

# SQLAlchemy + PostgreSQL JSONB imports
from sqlalchemy import create_engine, Column, Integer, String, Float, Boolean, DateTime
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.types import JSON
from sqlalchemy.orm import declarative_base, sessionmaker, Session

# =====================================================================
# 0. ENVIRONMENT & POSTGRESQL DATABASE CONFIGURATION (LOADED FROM .env)
# =====================================================================
DATABASE_URL = os.getenv("DATABASE_URL")
STRIPE_SECRET_KEY = os.getenv("STRIPE_SECRET_KEY", "")
API_HOST = os.getenv("API_HOST", "0.0.0.0")
API_PORT = int(os.getenv("API_PORT", "8000"))

Base = declarative_base()

# Use PostgreSQL native JSONB when connected to PostgreSQL
JsonDocumentType = JSONB().with_variant(JSON(), "sqlite")


class CarDocumentModel(Base):
    # PostgreSQL table storing Car Catalog entities with JSONB bookingSchedules
    __tablename__ = "cars_catalog"

    id = Column(Integer, primary_key=True, index=True)
    doc_id = Column(String(64), unique=True, index=True)
    model = Column(String(120), nullable=False)
    year = Column(Integer, nullable=False)
    category = Column(String(60), default="Compact")
    transmission = Column(String(40), default="Automatic")
    fuel = Column(String(40), default="Petrol")
    seats = Column(Integer, default=5)
    daily_rate = Column(Float, nullable=False)
    lat = Column(Float, nullable=False)
    lon = Column(Float, nullable=False)
    speed_kmh = Column(Integer, default=0)
    heading = Column(String(10), default="NE")
    location_name = Column(String(160), default="Tunis")
    photo = Column(String(500))
    available = Column(Boolean, default=True)
    fleet_status = Column(String(40), default="READY")
    fuel_level_percent = Column(Integer, default=90)
    booking_schedules = Column(JsonDocumentType, default=list)


class CustomerDocumentModel(Base):
    # PostgreSQL table storing flexible NoSQL-style customer profiles in JSONB
    __tablename__ = "customers_documents"

    id = Column(Integer, primary_key=True, index=True)
    doc_id = Column(String(64), unique=True, index=True)
    name = Column(String(120), nullable=False)
    password = Column(String(120), nullable=False)
    cin = Column(String(20), nullable=True)
    profile_doc = Column(JsonDocumentType, nullable=False)


class BookingInvoiceModel(Base):
    # PostgreSQL table storing completed bookings, SOAP prices, OTP & driver dispatch
    __tablename__ = "bookings_invoices"

    id = Column(Integer, primary_key=True, index=True)
    invoice_number = Column(String(64), unique=True, index=True)
    customer_doc_id = Column(String(64), index=True)
    car_id = Column(Integer, nullable=False)
    total_price_tnd = Column(Float, nullable=False)
    invoice_payload = Column(JsonDocumentType, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)


POSTGRES_CONNECTED = False
engine = None
SessionLocal = None

if DATABASE_URL:
    try:
        engine = create_engine(DATABASE_URL, pool_pre_ping=True)
        with engine.connect() as conn:
            pass
        SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
        Base.metadata.create_all(bind=engine)
        POSTGRES_CONNECTED = True
        print("[OK] Connected to PostgreSQL using DATABASE_URL from .env")
    except Exception as db_err:
        print(f"[WARN] PostgreSQL not reachable ({db_err}). Falling back to in-memory store.")
else:
    print("[WARN] DATABASE_URL not found in .env. Running in-memory fallback mode.")


def get_db():
    if not POSTGRES_CONNECTED or SessionLocal is None:
        yield None
        return
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


app = FastAPI(
    title="Tulsa Car Rental - RESTful Cars Catalog (PostgreSQL + JSONB)",
    description="SOA REST API backed by PostgreSQL with JSONB document columns, reading secrets securely from .env.",
    version="3.1.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def relative_date(offset_days: int) -> str:
    return (datetime.now() + timedelta(days=offset_days)).strftime("%Y-%m-%d")


CARS_COLLECTION: List[Dict[str, Any]] = [
    {
        "id": 1,
        "_id": "car_doc_01",
        "model": "Suzuki Swift",
        "year": 2017,
        "category": "Compact",
        "transmission": "Manual",
        "fuel": "Petrol",
        "seats": 5,
        "daily_rate": 90.0,
        "lat": 36.8065,
        "lon": 10.1815,
        "speed_kmh": 42,
        "heading": "NE",
        "locationName": "Tunis Downtown (Habib Bourguiba)",
        "photo": "https://images.unsplash.com/photo-1549399542-7e3f8b79c341?auto=format&fit=crop&w=600&q=80",
        "available": True,
        "fleetStatus": "READY",
        "fuelLevelPercent": 90,
        "bookingSchedules": []
    },
    {
        "id": 2,
        "_id": "car_doc_02",
        "model": "Honda ZR-V Hybrid",
        "year": 2023,
        "category": "SUV",
        "transmission": "Automatic",
        "fuel": "Hybrid",
        "seats": 5,
        "daily_rate": 210.0,
        "lat": 36.8485,
        "lon": 10.2700,
        "speed_kmh": 58,
        "heading": "E",
        "locationName": "Les Berges du Lac 2",
        "photo": "https://images.unsplash.com/photo-1568844293986-8d0400bd4745?auto=format&fit=crop&w=600&q=80",
        "available": True,
        "fleetStatus": "READY",
        "fuelLevelPercent": 95,
        "bookingSchedules": []
    },
    {
        "id": 3,
        "_id": "car_doc_03",
        "model": "Volkswagen Golf 8 R-Line",
        "year": 2022,
        "category": "Hatchback",
        "transmission": "Automatic",
        "fuel": "Petrol",
        "seats": 5,
        "daily_rate": 160.0,
        "lat": 36.8780,
        "lon": 10.3240,
        "speed_kmh": 35,
        "heading": "NW",
        "locationName": "La Marsa Corniche",
        "photo": "https://images.unsplash.com/photo-1541899481282-d53bffe3c35d?auto=format&fit=crop&w=600&q=80",
        "available": True,
        "fleetStatus": "WITH_CUSTOMER",
        "fuelLevelPercent": 65,
        "bookingSchedules": [
            {
                "fromDate": relative_date(0),
                "toDate": relative_date(2),
                "fromTime": "08:00",
                "toTime": "18:00",
                "bookedBy": "cust_104 (Youssef Khelifi)"
            }
        ]
    },
    {
        "id": 4,
        "_id": "car_doc_04",
        "model": "Hyundai i20 N-Line",
        "year": 2021,
        "category": "Compact",
        "transmission": "Automatic",
        "fuel": "Petrol",
        "seats": 5,
        "daily_rate": 110.0,
        "lat": 36.8188,
        "lon": 10.1658,
        "speed_kmh": 49,
        "heading": "SE",
        "locationName": "Bardo / Manouba Hub",
        "photo": "https://images.unsplash.com/photo-1609521263047-f8f205293f24?auto=format&fit=crop&w=600&q=80",
        "available": True,
        "fleetStatus": "READY",
        "fuelLevelPercent": 85,
        "bookingSchedules": []
    },
    {
        "id": 5,
        "_id": "car_doc_05",
        "model": "Mercedes-Benz C200 AMG",
        "year": 2023,
        "category": "Luxury Sedan",
        "transmission": "Automatic",
        "fuel": "Hybrid",
        "seats": 5,
        "daily_rate": 340.0,
        "lat": 36.8350,
        "lon": 10.2380,
        "speed_kmh": 0,
        "heading": "N",
        "locationName": "Les Berges du Lac 1 VIP Hub",
        "photo": "https://images.unsplash.com/photo-1618843479313-40f8afb4b4d8?auto=format&fit=crop&w=600&q=80",
        "available": True,
        "fleetStatus": "WITH_CUSTOMER",
        "fuelLevelPercent": 80,
        "bookingSchedules": [
            {
                "fromDate": relative_date(1),
                "toDate": relative_date(4),
                "fromTime": "09:00",
                "toTime": "20:00",
                "bookedBy": "cust_114 (Sonia Belhaj)"
            }
        ]
    },
    {
        "id": 6,
        "_id": "car_doc_06",
        "model": "Kia Sportage GT-Line",
        "year": 2024,
        "category": "SUV",
        "transmission": "Automatic",
        "fuel": "Diesel",
        "seats": 5,
        "daily_rate": 230.0,
        "lat": 36.8510,
        "lon": 10.1995,
        "speed_kmh": 52,
        "heading": "SW",
        "locationName": "Tunis Carthage Airport (TUN)",
        "photo": "https://images.unsplash.com/photo-1606664515524-ed2f786a0bd6?auto=format&fit=crop&w=600&q=80",
        "available": True,
        "fleetStatus": "READY",
        "fuelLevelPercent": 100,
        "bookingSchedules": []
    },
    {
        "id": 7,
        "_id": "car_doc_07",
        "model": "Peugeot 208 GT",
        "year": 2022,
        "category": "City",
        "transmission": "Automatic",
        "fuel": "Petrol",
        "seats": 5,
        "daily_rate": 120.0,
        "lat": 36.8620,
        "lon": 10.1640,
        "speed_kmh": 38,
        "heading": "W",
        "locationName": "Ennasr 2 / Ariana Center",
        "photo": "https://images.unsplash.com/photo-1552519507-da3b142c6e3d?auto=format&fit=crop&w=600&q=80",
        "available": True,
        "fleetStatus": "READY",
        "fuelLevelPercent": 88,
        "bookingSchedules": []
    },
    {
        "id": 8,
        "_id": "car_doc_08",
        "model": "Toyota Corolla Cross Hybrid",
        "year": 2023,
        "category": "SUV",
        "transmission": "Automatic",
        "fuel": "Hybrid",
        "seats": 5,
        "daily_rate": 195.0,
        "lat": 36.8440,
        "lon": 10.1960,
        "speed_kmh": 44,
        "heading": "NE",
        "locationName": "Centre Urbain Nord",
        "photo": "https://images.unsplash.com/photo-1621007947382-bb3c3994e3fb?auto=format&fit=crop&w=600&q=80",
        "available": True,
        "fleetStatus": "READY",
        "fuelLevelPercent": 92,
        "bookingSchedules": [
            {
                "fromDate": relative_date(0),
                "toDate": relative_date(3),
                "fromTime": "10:00",
                "toTime": "19:00",
                "bookedBy": "cust_111 (Fares Oueslati)"
            }
        ]
    },
    {
        "id": 9,
        "_id": "car_doc_09",
        "model": "Dacia Duster 4x4",
        "year": 2021,
        "category": "SUV",
        "transmission": "Manual",
        "fuel": "Diesel",
        "seats": 5,
        "daily_rate": 135.0,
        "lat": 36.7690,
        "lon": 10.2360,
        "speed_kmh": 0,
        "heading": "N",
        "locationName": "Ben Arous / Megrine Hub",
        "photo": "https://images.unsplash.com/photo-1533473359331-0135ef1b58bf?auto=format&fit=crop&w=600&q=80",
        "available": False,
        "fleetStatus": "MAINTENANCE",
        "fuelLevelPercent": 30,
        "bookingSchedules": []
    },
    {
        "id": 10,
        "_id": "car_doc_10",
        "model": "BMW 320i M-Sport",
        "year": 2023,
        "category": "Luxury Sedan",
        "transmission": "Automatic",
        "fuel": "Petrol",
        "seats": 5,
        "daily_rate": 310.0,
        "lat": 36.9120,
        "lon": 10.2890,
        "speed_kmh": 40,
        "heading": "S",
        "locationName": "Gammarth Marina Lounge",
        "photo": "https://images.unsplash.com/photo-1555215695-3004980ad54e?auto=format&fit=crop&w=600&q=80",
        "available": True,
        "fleetStatus": "READY",
        "fuelLevelPercent": 95,
        "bookingSchedules": []
    },
    {
        "id": 11,
        "_id": "car_doc_11",
        "model": "Renault Clio 5 Alpine",
        "year": 2023,
        "category": "Compact",
        "transmission": "Manual",
        "fuel": "Petrol",
        "seats": 5,
        "daily_rate": 105.0,
        "lat": 36.8890,
        "lon": 10.2350,
        "speed_kmh": 47,
        "heading": "E",
        "locationName": "La Soukra / Chotrana",
        "photo": "https://images.unsplash.com/photo-1549399542-7e3f8b79c341?auto=format&fit=crop&w=600&q=80",
        "available": True,
        "fleetStatus": "READY",
        "fuelLevelPercent": 84,
        "bookingSchedules": [
            {
                "fromDate": relative_date(1),
                "toDate": relative_date(1),
                "fromTime": "08:00",
                "toTime": "14:00",
                "bookedBy": "cust_109 (Tarek Zouari)"
            }
        ]
    },
    {
        "id": 12,
        "_id": "car_doc_12",
        "model": "Seat Ibiza FR",
        "year": 2022,
        "category": "City",
        "transmission": "Automatic",
        "fuel": "Petrol",
        "seats": 5,
        "daily_rate": 115.0,
        "lat": 36.8280,
        "lon": 10.1750,
        "speed_kmh": 36,
        "heading": "W",
        "locationName": "Mutuelleville / Belvedere",
        "photo": "https://images.unsplash.com/photo-1609521263047-f8f205293f24?auto=format&fit=crop&w=600&q=80",
        "available": True,
        "fleetStatus": "READY",
        "fuelLevelPercent": 90,
        "bookingSchedules": []
    }
]

SEED_CUSTOMERS: List[Dict[str, Any]] = [
    {
        "_id": "cust_101",
        "name": "Helmi Ben Salem",
        "password": "123456",
        "cin": "08451239",
        "emails": ["helmi@polytech.tn", "helmi.bensalem@gmail.com"],
        "phones": ["+216 55 123 456", "+216 20 445 566"],
        "addresses": [
            {"label": "Home (Lac 2)", "street": "14 Rue du Lac Biwa, Les Berges du Lac 2, Tunis", "lat": 36.8485, "lon": 10.2700},
            {"label": "University (Polytech)", "street": "Rue du Lac Constance, Tunis", "lat": 36.8390, "lon": 10.2420}
        ]
    },
    {
        "_id": "cust_102",
        "name": "Sarra Ben Ali",
        "password": "123456",
        "cin": "09321456",
        "email": "sarra.benali@tunis.tn"
    },
    {
        "_id": "cust_103",
        "name": "Sami Boujelbene",
        "password": "123456",
        "cin": "07412589",
        "phones": ["+216 22 998 877"]
    }
]


def seed_postgresql_if_empty():
    if not POSTGRES_CONNECTED or SessionLocal is None:
        return
    db = SessionLocal()
    try:
        if db.query(CarDocumentModel).count() == 0:
            for item in CARS_COLLECTION:
                db.add(CarDocumentModel(
                    id=item["id"],
                    doc_id=item["_id"],
                    model=item["model"],
                    year=item["year"],
                    category=item["category"],
                    transmission=item["transmission"],
                    fuel=item["fuel"],
                    seats=item["seats"],
                    daily_rate=item["daily_rate"],
                    lat=item["lat"],
                    lon=item["lon"],
                    speed_kmh=item["speed_kmh"],
                    heading=item["heading"],
                    location_name=item["locationName"],
                    photo=item["photo"],
                    available=item["available"],
                    fleet_status=item["fleetStatus"],
                    fuel_level_percent=item["fuelLevelPercent"],
                    booking_schedules=item["bookingSchedules"]
                ))
            db.commit()

        if db.query(CustomerDocumentModel).count() == 0:
            for cust in SEED_CUSTOMERS:
                db.add(CustomerDocumentModel(
                    doc_id=cust["_id"],
                    name=cust["name"],
                    password=cust["password"],
                    cin=cust.get("cin"),
                    profile_doc=cust
                ))
            db.commit()
    finally:
        db.close()


seed_postgresql_if_empty()

OTP_STORE: Dict[str, str] = {}
GPS_TICK_COUNT = 0


def serialize_car_row(row: CarDocumentModel) -> Dict[str, Any]:
    return {
        "id": row.id,
        "_id": row.doc_id,
        "model": row.model,
        "year": row.year,
        "category": row.category,
        "transmission": row.transmission,
        "fuel": row.fuel,
        "seats": row.seats,
        "daily_rate": row.daily_rate,
        "lat": row.lat,
        "lon": row.lon,
        "speed_kmh": row.speed_kmh,
        "heading": row.heading,
        "locationName": row.location_name,
        "photo": row.photo,
        "available": row.available,
        "fleetStatus": row.fleet_status,
        "fuelLevelPercent": row.fuel_level_percent,
        "bookingSchedules": row.booking_schedules or []
    }


def calculate_distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    R = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2) ** 2
    )
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return round(R * c, 2)


@app.get("/api/cars")
def get_cars_catalog(
    lat: Optional[float] = Query(None, description="Customer latitude"),
    lon: Optional[float] = Query(None, description="Customer longitude"),
    radius_km: float = Query(50.0, description="Search radius in kilometers"),
    only_ready: bool = Query(False, description="Filter only READY cars"),
    db: Optional[Session] = Depends(get_db)
):
    source_cars = (
        [serialize_car_row(r) for r in db.query(CarDocumentModel).all()]
        if db is not None
        else CARS_COLLECTION
    )

    results = []
    for car in source_cars:
        if only_ready and car.get("fleetStatus") != "READY":
            continue

        car_doc = car.copy()
        if lat is not None and lon is not None:
            dist = calculate_distance_km(lat, lon, car["lat"], car["lon"])
            if dist <= radius_km:
                car_doc["distance_km"] = dist
                results.append(car_doc)
        else:
            car_doc["distance_km"] = 0.0
            results.append(car_doc)

    results.sort(key=lambda item: item["distance_km"])
    return {
        "service": "RESTful Cars Catalog",
        "database": "PostgreSQL (JSONB)" if db is not None else "In-Memory Fallback",
        "protocol": "REST JSON",
        "count": len(results),
        "customer_location": {"lat": lat, "lon": lon} if (lat is not None and lon is not None) else None,
        "cars": results
    }


@app.get("/api/cars/{car_id}")
def get_car_by_id(car_id: int, db: Optional[Session] = Depends(get_db)):
    if db is not None:
        row = db.query(CarDocumentModel).filter(CarDocumentModel.id == car_id).first()
        if row:
            return serialize_car_row(row)
        raise HTTPException(status_code=404, detail=f"Car with id={car_id} not found in PostgreSQL")

    for car in CARS_COLLECTION:
        if car["id"] == car_id:
            return car
    raise HTTPException(status_code=404, detail=f"Car with id={car_id} not found")


@app.post("/api/cars/gps-simulate")
def simulate_live_gps(
    lat: float = Query(36.8065),
    lon: float = Query(10.1815),
    radius_km: float = Query(50.0),
    db: Optional[Session] = Depends(get_db)
):
    global GPS_TICK_COUNT
    GPS_TICK_COUNT += 1
    headings = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]

    if db is not None:
        rows = db.query(CarDocumentModel).all()
        for idx, row in enumerate(rows):
            if row.fleet_status == "MAINTENANCE":
                continue
            angle = (GPS_TICK_COUNT * 0.45) + (idx * 1.57)
            row.lat = round(row.lat + math.sin(angle) * 0.0028, 4)
            row.lon = round(row.lon + math.cos(angle) * 0.0032, 4)
            row.speed_kmh = int(32 + abs(math.sin(angle)) * 45)
            row.heading = headings[(GPS_TICK_COUNT + idx) % len(headings)]
        db.commit()
    else:
        for idx, car in enumerate(CARS_COLLECTION):
            if car.get("fleetStatus") == "MAINTENANCE":
                continue
            angle = (GPS_TICK_COUNT * 0.45) + (idx * 1.57)
            car["lat"] = round(car["lat"] + math.sin(angle) * 0.0028, 4)
            car["lon"] = round(car["lon"] + math.cos(angle) * 0.0032, 4)
            car["speed_kmh"] = int(32 + abs(math.sin(angle)) * 45)
            car["heading"] = headings[(GPS_TICK_COUNT + idx) % len(headings)]

    catalog_resp = get_cars_catalog(lat=lat, lon=lon, radius_km=radius_km, db=db)
    return {
        "tick": GPS_TICK_COUNT,
        "database": "PostgreSQL" if db is not None else "In-Memory",
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "count": catalog_resp["count"],
        "cars": catalog_resp["cars"]
    }


class CustomerLoginRequest(BaseModel):
    identifier: str
    password: str


@app.post("/api/customers/login")
def login_customer_postgres(payload: CustomerLoginRequest, db: Optional[Session] = Depends(get_db)):
    ident = payload.identifier.strip()
    if db is not None:
        all_rows = db.query(CustomerDocumentModel).all()
        for row in all_rows:
            doc = row.profile_doc or {}
            emails = [e.lower() for e in (doc.get("emails") or [])]
            if doc.get("email"):
                emails.append(doc["email"].lower())
            phones = list(doc.get("phones") or [])
            if doc.get("phone"):
                phones.append(doc["phone"])

            if (ident.lower() in emails or ident in phones) and row.password == payload.password:
                return {"authenticated": True, "storage": "PostgreSQL JSONB", "customer": doc}
        raise HTTPException(status_code=401, detail="Invalid email/phone or password")

    return {"authenticated": True, "storage": "Fallback", "identifier": ident}


@app.get("/api/attt/check/{id_number}")
def check_attt_licence(id_number: str):
    if len(id_number) != 8 or not id_number.isdigit():
        return {
            "id_number": id_number,
            "valid": False,
            "status": "INVALID_FORMAT",
            "message": "ID number must be an 8-digit numeric string."
        }

    if id_number.endswith("00"):
        return {
            "id_number": id_number,
            "valid": False,
            "status": "SUSPENDED",
            "message": "ATTT Alert: Driving licence associated with this ID is suspended."
        }

    return {
        "id_number": id_number,
        "valid": True,
        "licence_Category": "B",
        "status": "ACTIVE",
        "message": "ATTT Verification Successful: Valid Category B Driving Licence."
    }


class OtpSendRequest(BaseModel):
    channel: str
    destination: str


class OtpVerifyRequest(BaseModel):
    channel: str
    destination: str
    code: str


@app.post("/api/otp/send")
def send_otp(payload: OtpSendRequest):
    code = str(random.randint(100000, 999999))
    OTP_STORE[payload.destination] = code
    return {
        "sent": True,
        "channel": payload.channel.upper(),
        "destination": payload.destination,
        "demo_otp_code": code,
        "expires_in_seconds": 300,
        "message": f"OTP dispatched via {payload.channel.upper()} to {payload.destination}"
    }


@app.post("/api/otp/verify")
def verify_otp(payload: OtpVerifyRequest):
    expected = OTP_STORE.get(payload.destination)
    is_valid = expected is not None and payload.code == expected
    return {
        "destination": payload.destination,
        "verified": is_valid,
        "status": "CONFIRMED" if is_valid else "INVALID_OTP",
        "message": "Reservation OTP verified successfully." if is_valid else "Invalid OTP code."
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=API_HOST, port=API_PORT)
