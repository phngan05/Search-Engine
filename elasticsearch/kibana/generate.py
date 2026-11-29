"""Generate portable Kibana 8 saved objects with Vega panels backed by Elasticsearch."""
import json
from pathlib import Path


def objects(index="papers-v1"):
    view = {"id": "paper-atlas-view", "type": "index-pattern", "attributes": {"title": index, "timeFieldName": "published_date"}, "references": []}
    result = [view]
    charts = [
        ("categories", "Papers by subject", "category_code", "bar"),
        ("timeline", "Publication timeline", "published_date", "line"),
        ("authors", "First authors", "first_author.keyword", "bar"),
        ("length", "Abstract word counts", "summary_word_count", "bar"),
    ]
    for slug, title, field, mark in charts:
        aggregation = ({"date_histogram": {"field": field, "calendar_interval": "month"}} if slug == "timeline" else
                       {"histogram": {"field": field, "interval": 25}} if slug == "length" else
                       {"terms": {"field": field, "size": 12}})
        spec = {"$schema": "https://vega.github.io/schema/vega-lite/v5.json", "autosize": {"type": "fit", "contains": "padding"},
                "data": {"url": {"%context%": True, "%timefield%": "published_date", "index": index,
                                   "body": {"size": 0, "aggs": {"values": aggregation}}}, "format": {"property": "aggregations.values.buckets"}},
                "mark": {"type": mark, "color": "#286650", "tooltip": True},
                "encoding": {"x": {"field": "key", "type": "temporal" if slug == "timeline" else "quantitative" if slug == "length" else "nominal", "title": title},
                             "y": {"field": "doc_count", "type": "quantitative", "title": "Papers"}}}
        result.append({"id": f"atlas-{slug}", "type": "visualization", "references": [],
                       "attributes": {"title": title, "visState": json.dumps({"title": title, "type": "vega", "params": {"spec": json.dumps(spec)}, "aggs": []}),
                                      "uiStateJSON": "{}", "kibanaSavedObjectMeta": {"searchSourceJSON": "{}"}}})
    for slug, title, agg in [
        ("total", "Total papers", {"count": {"value_count": {"field": "id"}}}),
        ("subjects", "Unique subjects", {"count": {"cardinality": {"field": "category_code"}}}),
    ]:
        spec = {"$schema": "https://vega.github.io/schema/vega-lite/v5.json",
                "data": {"url": {"%context%": True, "%timefield%": "published_date", "index": index, "body": {"size": 0, "aggs": agg}}, "format": {"property": "aggregations.count"}},
                "mark": {"type": "text", "fontSize": 46, "color": "#286650"}, "encoding": {"text": {"field": "value", "type": "quantitative"}}}
        result.append({"id": f"atlas-{slug}", "type": "visualization", "references": [], "attributes": {
            "title": title, "visState": json.dumps({"title": title, "type": "vega", "params": {"spec": json.dumps(spec)}, "aggs": []}),
            "uiStateJSON": "{}", "kibanaSavedObjectMeta": {"searchSourceJSON": "{}"}}})
    panels = []
    refs = []
    for i, slug in enumerate(["total", "subjects", "categories", "timeline", "authors", "length"]):
        name = f"panel_{i}"
        refs.append({"name": name, "type": "visualization", "id": f"atlas-{slug}"})
        panels.append({"panelIndex": str(i), "panelRefName": name, "type": "visualization", "embeddableConfig": {},
                       "gridData": {"x": (i % 2) * 24, "y": 0 if i < 2 else 8 + ((i - 2) // 2) * 15, "w": 24, "h": 8 if i < 2 else 15, "i": str(i)}})
    result.append({"id": "paper-atlas-dashboard", "type": "dashboard", "references": refs, "attributes": {
        "title": "Paper Atlas · Corpus overview", "description": "Corpus statistics. Use the time picker for publication dates. Seed documents are synthetic.",
        "panelsJSON": json.dumps(panels), "optionsJSON": json.dumps({"useMargins": True, "hidePanelTitles": False}),
        "timeRestore": True, "timeFrom": "1990-01-01T00:00:00.000Z", "timeTo": "now",
        "kibanaSavedObjectMeta": {"searchSourceJSON": "{}"}}})
    # Register the data view on each visualization so dashboard filter controls
    # can discover category/date fields even though Vega builds its own ES query.
    for saved_object in result:
        if saved_object["type"] == "visualization":
            ref = "kibanaSavedObjectMeta.searchSourceJSON.index"
            saved_object["references"] = [{"name": ref, "type": "index-pattern", "id": "paper-atlas-view"}]
            saved_object["attributes"]["kibanaSavedObjectMeta"]["searchSourceJSON"] = json.dumps({"indexRefName": ref})
    return result


if __name__ == "__main__":
    Path(__file__).with_name("dashboard.ndjson").write_text("\n".join(json.dumps(o) for o in objects()) + "\n", encoding="utf-8")
