"""The shapes of report the service accepts, and the one shape it keeps.

Two outside shapes were chosen so the test data looks like what decoders
really produce: optional fields, mixed units and placeholder values.

Aircraft: the aircraft.json document written by dump1090, the decoder a
FlightAware receiver runs. Field names and units are from its README-json.md:
https://github.com/flightaware/dump1090/blob/master/README-json.md

Drones: the field names and units of the MAVLink OPEN_DRONE_ID_BASIC_ID and
OPEN_DRONE_ID_LOCATION messages:
https://mavlink.io/en/messages/common.html#OPEN_DRONE_ID_LOCATION
Those messages are binary. The JSON wrapper around the fields is this
project's own, and uas_id is carried as text.

Both are converted here, at the door, to one internal Track in metres and
metres per second. Keys this service does not use are ignored.
"""

from datetime import UTC, datetime, timedelta
from typing import Literal

from pydantic import BaseModel, Field

MAX_BATCH_SIZE = 500

FEET_TO_METRES = 0.3048
KNOTS_TO_METRES_PER_SECOND = 0.514444

# Placeholder values the Open Drone ID location message uses for "unknown".
DRONE_DIRECTION_UNKNOWN = 36100
DRONE_SPEED_UNKNOWN = 25500
DRONE_ALTITUDE_UNKNOWN = -1000
DRONE_TIMESTAMP_UNKNOWN = 0xFFFF


class Track(BaseModel):
    """The internal shape. One position report for one object."""

    track_id: str
    source: Literal["aircraft", "drone"]
    observed_at: datetime
    lat: float
    lon: float
    altitude_m: float | None = None
    speed_mps: float | None = None
    heading_deg: float | None = None


# --- Aircraft: dump1090 aircraft.json -------------------------------------


class Aircraft(BaseModel):
    """One entry in aircraft.json. The decoder omits keys it has no data for."""

    hex: str = Field(min_length=6, max_length=7, pattern=r"^~?[0-9A-Fa-f]{6}$")
    lat: float | None = Field(default=None, ge=-90, le=90)
    lon: float | None = Field(default=None, ge=-180, le=180)
    # Feet, or the word "ground". readsb documents this field as "a number OR
    # \"ground\" as a string"; dump1090's own page lists feet only.
    alt_baro: float | str | None = None
    alt_geom: float | None = None  # feet
    gs: float | None = Field(default=None, ge=0)  # ground speed, knots
    track: float | None = Field(default=None, ge=0, lt=360)  # degrees
    seen: float | None = Field(default=None, ge=0)  # seconds before "now"
    seen_pos: float | None = Field(default=None, ge=0)  # seconds before "now"


class AircraftDocument(BaseModel):
    now: float = Field(gt=0)  # seconds since 1970, when the document was written
    aircraft: list[Aircraft] = Field(min_length=1, max_length=MAX_BATCH_SIZE)


def aircraft_to_tracks(document: AircraftDocument) -> tuple[list[Track], int]:
    """Convert a document to tracks. Returns the tracks and how many had no position."""
    tracks = []
    skipped = 0
    for entry in document.aircraft:
        if entry.lat is None or entry.lon is None:
            skipped += 1
            continue
        age = entry.seen_pos if entry.seen_pos is not None else (entry.seen or 0)
        feet = entry.alt_baro if isinstance(entry.alt_baro, int | float) else entry.alt_geom
        if feet is None and entry.alt_baro == "ground":
            feet = 0
        tracks.append(
            Track(
                track_id=entry.hex.lower(),
                source="aircraft",
                observed_at=datetime.fromtimestamp(document.now - age, UTC),
                lat=entry.lat,
                lon=entry.lon,
                altitude_m=None if feet is None else feet * FEET_TO_METRES,
                speed_mps=None if entry.gs is None else entry.gs * KNOTS_TO_METRES_PER_SECOND,
                heading_deg=entry.track,
            )
        )
    return tracks, skipped


# --- Drones: Open Drone ID Basic ID and Location fields --------------------


class DroneBasicId(BaseModel):
    id_type: int = Field(ge=0, le=255)
    ua_type: int = Field(ge=0, le=255)
    uas_id: str = Field(min_length=1, max_length=20)


class DroneLocation(BaseModel):
    status: int = Field(ge=0, le=255)
    direction: int = Field(ge=0, le=DRONE_DIRECTION_UNKNOWN)  # hundredths of a degree
    speed_horizontal: int = Field(ge=0, le=DRONE_SPEED_UNKNOWN)  # cm/s
    latitude: int = Field(ge=-900_000_000, le=900_000_000)  # degrees x 10,000,000
    longitude: int = Field(ge=-1_800_000_000, le=1_800_000_000)
    altitude_barometric: float = DRONE_ALTITUDE_UNKNOWN  # metres
    altitude_geodetic: float = DRONE_ALTITUDE_UNKNOWN  # metres
    timestamp: float = DRONE_TIMESTAMP_UNKNOWN  # seconds past the full UTC hour


class DroneReport(BaseModel):
    basic_id: DroneBasicId
    location: DroneLocation


class DroneBatch(BaseModel):
    reports: list[DroneReport] = Field(min_length=1, max_length=MAX_BATCH_SIZE)


def drone_observed_at(timestamp: float, received_at: datetime) -> datetime:
    """Turn "seconds past the hour" into a full time, using when it was received."""
    if timestamp == DRONE_TIMESTAMP_UNKNOWN or not 0 <= timestamp < 3600:
        return received_at
    hour = received_at.replace(minute=0, second=0, microsecond=0)
    observed = hour + timedelta(seconds=timestamp)
    # A report sent just before the hour and received just after it belongs
    # to the previous hour.
    if observed > received_at + timedelta(minutes=1):
        observed -= timedelta(hours=1)
    return observed


def drones_to_tracks(batch: DroneBatch, received_at: datetime) -> tuple[list[Track], int]:
    """Convert a batch to tracks. Returns the tracks and how many had no position."""
    tracks = []
    skipped = 0
    for report in batch.reports:
        loc = report.location
        if loc.latitude == 0 and loc.longitude == 0:  # the message's "unknown"
            skipped += 1
            continue
        altitude = loc.altitude_geodetic
        if altitude == DRONE_ALTITUDE_UNKNOWN:
            altitude = loc.altitude_barometric
        tracks.append(
            Track(
                track_id=report.basic_id.uas_id,
                source="drone",
                observed_at=drone_observed_at(loc.timestamp, received_at),
                lat=loc.latitude / 1e7,
                lon=loc.longitude / 1e7,
                altitude_m=None if altitude == DRONE_ALTITUDE_UNKNOWN else altitude,
                speed_mps=(
                    None
                    if loc.speed_horizontal == DRONE_SPEED_UNKNOWN
                    else loc.speed_horizontal / 100
                ),
                heading_deg=(
                    None if loc.direction == DRONE_DIRECTION_UNKNOWN else loc.direction / 100
                ),
            )
        )
    return tracks, skipped
