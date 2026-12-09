"""Send simulated aircraft and drone position reports to the ingest service.

Every value here is invented. Nothing is received from a real aircraft, drone
or sensor. The reports use the two shapes the service accepts (see
app/shapes.py), so the load looks like what real decoders produce.

The sender works to a clock. It sends each batch at its scheduled time whether
or not earlier batches have been answered. A sender that waits for each answer
slows down when the service slows down, and that hides the problem being
measured.

    python -m simulator.simulate --rate 5000 --duration 30
"""

import argparse
import asyncio
import json
import math
import random
import time
from datetime import UTC, datetime

import httpx

# An arbitrary box of sky for the invented objects to move in.
BOX = {"lat": (39.0, 41.0), "lon": (-101.0, -99.0)}
METRES_PER_DEGREE = 111_000

# Codes from the MAVLink Open Drone ID enums (MAV_ODID_ID_TYPE, MAV_ODID_UA_TYPE,
# MAV_ODID_STATUS). The serial numbers this simulator invents are placeholders
# and do not follow the real serial number format.
ID_TYPE_SERIAL_NUMBER = 1
UA_TYPE_MULTIROTOR = 2  # "helicopter or multirotor"
STATUS_AIRBORNE = 2


def new_object(number: int, drone_share: float) -> dict:
    is_drone = random.random() < drone_share
    return {
        "id": f"SIM{number:09d}" if is_drone else f"{number:06x}",
        "is_drone": is_drone,
        "lat": random.uniform(*BOX["lat"]),
        "lon": random.uniform(*BOX["lon"]),
        "altitude_m": random.uniform(20, 120) if is_drone else random.uniform(3_000, 12_000),
        "speed_mps": random.uniform(0, 20) if is_drone else random.uniform(120, 260),
        "heading_deg": random.uniform(0, 359.9),
    }


def move(obj: dict, seconds: float) -> None:
    """Advance one object along its heading and keep it inside the box."""
    distance = obj["speed_mps"] * seconds
    heading = math.radians(obj["heading_deg"])
    obj["lat"] += distance * math.cos(heading) / METRES_PER_DEGREE
    obj["lon"] += (
        distance * math.sin(heading) / (METRES_PER_DEGREE * math.cos(math.radians(obj["lat"])))
    )
    inside = BOX["lat"][0] <= obj["lat"] <= BOX["lat"][1] and (
        BOX["lon"][0] <= obj["lon"] <= BOX["lon"][1]
    )
    if not inside:
        obj["lat"] = min(max(obj["lat"], BOX["lat"][0]), BOX["lat"][1])
        obj["lon"] = min(max(obj["lon"], BOX["lon"][0]), BOX["lon"][1])
        obj["heading_deg"] = (obj["heading_deg"] + 180) % 360


def aircraft_document(batch: list[dict]) -> dict:
    """The aircraft.json layout: feet, knots, and a shared "now"."""
    return {
        "now": round(time.time(), 1),
        "aircraft": [
            {
                "hex": obj["id"],
                "lat": round(obj["lat"], 6),
                "lon": round(obj["lon"], 6),
                "alt_baro": round(obj["altitude_m"] / 0.3048),
                "gs": round(obj["speed_mps"] / 0.514444, 1),
                "track": round(obj["heading_deg"], 1),
                "seen": 0.1,
                "seen_pos": 0.1,
            }
            for obj in batch
        ],
    }


def drone_batch(batch: list[dict]) -> dict:
    """Open Drone ID field names and units: scaled integers, seconds past the hour."""
    now = datetime.now(UTC)
    past_the_hour = round(now.minute * 60 + now.second + now.microsecond / 1e6, 1)
    return {
        "reports": [
            {
                "basic_id": {
                    "id_type": ID_TYPE_SERIAL_NUMBER,
                    "ua_type": UA_TYPE_MULTIROTOR,
                    "uas_id": obj["id"],
                },
                "location": {
                    "status": STATUS_AIRBORNE,
                    "direction": round(obj["heading_deg"] * 100),
                    "speed_horizontal": round(obj["speed_mps"] * 100),
                    "latitude": round(obj["lat"] * 1e7),
                    "longitude": round(obj["lon"] * 1e7),
                    "altitude_geodetic": round(obj["altitude_m"], 1),
                    "timestamp": past_the_hour,
                },
            }
            for obj in batch
        ]
    }


def percentile(sorted_values: list[float], fraction: float) -> float:
    if not sorted_values:
        return 0.0
    index = min(len(sorted_values) - 1, int(fraction * len(sorted_values)))
    return sorted_values[index]


async def run(args: argparse.Namespace, transport: httpx.AsyncBaseTransport | None = None) -> dict:
    objects = [new_object(n, args.drone_share) for n in range(args.objects)]
    interval = args.batch / args.rate  # seconds between batches
    total_batches = int(args.duration / interval)
    latencies_ms: list[float] = []
    counts = {"accepted": 0, "refused": 0, "resent": 0, "not_delivered": 0, "failed": 0}
    aircraft = [o for o in objects if not o["is_drone"]]
    drones = [o for o in objects if o["is_drone"]]

    async def send(client: httpx.AsyncClient, path: str, body: dict, size: int) -> None:
        give_up_at = time.perf_counter() + args.resend_for
        while True:
            started = time.perf_counter()
            try:
                response = await client.post(path, json=body)
            except httpx.HTTPError:
                counts["failed"] += size
                return
            latencies_ms.append((time.perf_counter() - started) * 1000)
            if response.status_code == 202:
                counts["accepted"] += size
                return
            if response.status_code != 503:
                counts["failed"] += size
                return
            counts["refused"] += size
            if not args.resend or time.perf_counter() >= give_up_at:
                counts["not_delivered"] += size
                return
            # Wait as long as the service asked, plus a random extra, so that refused
            # batches do not all come back at the same moment. The body is unchanged:
            # the service stores a report once however many times it arrives.
            wait = float(response.headers.get("Retry-After", "1"))
            await asyncio.sleep(wait + random.uniform(0, wait))
            counts["resent"] += size

    limits = httpx.Limits(max_connections=args.connections)
    async with httpx.AsyncClient(
        base_url=args.url, limits=limits, timeout=10, transport=transport
    ) as client:
        started = time.perf_counter()
        tasks = []
        for number in range(total_batches):
            # Wait for this batch's scheduled time, not for the last answer.
            delay = started + number * interval - time.perf_counter()
            if delay > 0:
                await asyncio.sleep(delay)
            # Each batch holds one kind of object and goes to that kind's endpoint.
            send_drones = random.random() < len(drones) / len(objects)
            pool = drones if send_drones else aircraft
            batch = []
            for _ in range(args.batch):
                obj = random.choice(pool)
                move(obj, seconds=len(objects) / args.rate)
                batch.append(obj)
            if pool is drones:
                path, body = "/drones", drone_batch(batch)
            else:
                path, body = "/aircraft", aircraft_document(batch)
            tasks.append(asyncio.create_task(send(client, path, body, len(batch))))
        await asyncio.gather(*tasks)
        elapsed = time.perf_counter() - started
        service = (await client.get("/stats")).json()

    latencies_ms.sort()
    sent = total_batches * args.batch
    return {
        "target_messages_per_second": args.rate,
        "seconds": round(elapsed, 1),
        "messages_sent": sent,
        "messages_per_second_sent": round(sent / elapsed),
        "accepted": counts["accepted"],
        "refused_queue_full": counts["refused"],
        "resent": counts["resent"],
        "not_delivered": counts["not_delivered"],
        "failed": counts["failed"],
        "response_ms_median": round(percentile(latencies_ms, 0.50), 1),
        "response_ms_p95": round(percentile(latencies_ms, 0.95), 1),
        "response_ms_p99": round(percentile(latencies_ms, 0.99), 1),
        "service_stats_at_end": service,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--rate", type=int, default=2000, help="messages per second")
    parser.add_argument("--duration", type=int, default=20, help="seconds")
    parser.add_argument("--batch", type=int, default=100, help="messages per request")
    parser.add_argument("--objects", type=int, default=2000, help="objects in the sky")
    parser.add_argument("--drone-share", type=float, default=0.3)
    parser.add_argument("--connections", type=int, default=50)
    parser.add_argument(
        "--resend", action="store_true", help="send a refused batch again after the wait"
    )
    parser.add_argument(
        "--resend-for", type=float, default=60, help="seconds to keep trying one batch"
    )
    args = parser.parse_args()
    print(json.dumps(asyncio.run(run(args)), indent=2))


if __name__ == "__main__":
    main()
