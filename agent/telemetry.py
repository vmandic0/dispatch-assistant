"""Phoenix telemetrija za agenta (OpenInference instrumentacija za smolagents).

Phoenix je opcion: ako ne radi, setup() ispise upozorenje i agent radi bez telemetrije.
"""
import sys
import urllib.error
import urllib.request
from contextlib import nullcontext

from openinference.instrumentation import using_session
from openinference.semconv.trace import OpenInferenceSpanKindValues, SpanAttributes
from opentelemetry import trace

from prep.rag_search import setting

PROJECT_NAME = "tura-asistent"
DEFAULT_ENDPOINT = "http://localhost:6006"
CONNECT_TIMEOUT_S = 2

_provider = None


def _reachable(base):
    """Da li server na adresi odgovara (bilo kojim HTTP statusom)."""
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))   # lokalni server, bez proxy-ja
    try:
        opener.open(base, timeout=CONNECT_TIMEOUT_S).close()
    except urllib.error.HTTPError:
        return True
    except (OSError, ValueError):
        return False
    return True


def setup():
    """Ukljucuje instrumentaciju; vraca True ako je ukljucena. Nikad ne prekida rad agenta."""
    global _provider
    if _provider is not None:
        return True
    base = setting("PHOENIX_COLLECTOR_ENDPOINT", DEFAULT_ENDPOINT).rstrip("/").removesuffix("/v1/traces")
    try:
        if not _reachable(base):
            print(f"Upozorenje: Phoenix ne radi na {base}; nastavljam bez telemetrije.", file=sys.stderr)
            return False
        from openinference.instrumentation.smolagents import SmolagentsInstrumentor
        from phoenix.otel import register

        # batch=True: slanje ide u pozadini, pa spor ili ugasen Phoenix ne koci agenta
        provider = register(endpoint=f"{base}/v1/traces", project_name=PROJECT_NAME, batch=True, verbose=False)
        SmolagentsInstrumentor().instrument(tracer_provider=provider)
        _provider = provider
    except Exception as error:
        print(f"Upozorenje: telemetrija nije ukljucena ({error}); nastavljam bez nje.", file=sys.stderr)
        return False
    return True


def flush():
    """Salje preostale spanove pre kraja skripte."""
    if _provider is not None:
        _provider.force_flush()


def session(session_id):
    """Svi spanovi otvoreni unutar bloka dobijaju session.id."""
    return using_session(str(session_id)) if session_id else nullcontext()


def mark_tool_error(message):
    """Oznacava span alata koji se upravo izvrsava statusom ERROR; bez instrumentacije ne radi nista.

    Instrumentacija posle povratka iz alata postavlja OK, sto bi pregazilo ERROR (alat vraca tekst, ne baca
    izuzetak), pa se dalje promene statusa tog spana ignorisu.
    """
    span = trace.get_current_span()
    attributes = getattr(span, "attributes", None) or {}
    if attributes.get(SpanAttributes.OPENINFERENCE_SPAN_KIND) != OpenInferenceSpanKindValues.TOOL.value:
        return
    span.set_status(trace.Status(trace.StatusCode.ERROR, message))
    span.set_status = lambda *args, **kwargs: None
