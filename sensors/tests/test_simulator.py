"""Checks that the simulator sends a refused batch again when asked to, and
gives up on it when not."""

import argparse
import asyncio

import httpx

from simulator.simulate import run


def arguments(**changes) -> argparse.Namespace:
    settings = {
        "url": "http://service",
        "rate": 1000,
        "duration": 1,
        "batch": 100,
        "objects": 50,
        "drone_share": 0.3,
        "connections": 10,
        "resend": False,
        "resend_for": 5.0,
    }
    return argparse.Namespace(**{**settings, **changes})


def service_that_refuses_first(count: int) -> httpx.MockTransport:
    """Answers 503 to the first `count` batches and 202 to every one after."""
    seen = {"posts": 0}

    def answer(request: httpx.Request) -> httpx.Response:
        if request.method == "GET":
            return httpx.Response(200, json={})
        seen["posts"] += 1
        if seen["posts"] <= count:
            return httpx.Response(503, headers={"Retry-After": "0"})
        return httpx.Response(202)

    return httpx.MockTransport(answer)


def test_a_refused_batch_is_sent_again_until_accepted():
    result = asyncio.run(run(arguments(resend=True), service_that_refuses_first(4)))

    assert result["messages_sent"] == 1000
    assert result["accepted"] == 1000
    assert result["resent"] == 400
    assert result["not_delivered"] == 0
    assert result["failed"] == 0


def test_without_resend_a_refused_batch_is_not_delivered():
    result = asyncio.run(run(arguments(), service_that_refuses_first(4)))

    assert result["accepted"] == 600
    assert result["refused_queue_full"] == 400
    assert result["resent"] == 0
    assert result["not_delivered"] == 400


def test_resend_stops_after_the_time_allowed():
    always_full = service_that_refuses_first(10**9)
    result = asyncio.run(run(arguments(resend=True, resend_for=0.0, duration=1), always_full))

    assert result["accepted"] == 0
    assert result["not_delivered"] == 1000
