"use client";

import React, { useEffect, useRef, useState } from "react";

import {
  Map as MapLibreMap,
  NavigationControl,
  Popup,
  LngLatBounds,
  setWorkerUrl,
} from "maplibre-gl";

import "maplibre-gl/dist/maplibre-gl.css";

type MapMode = "sfh" | "twofour" | "gentrification";

type Props = {
  mode: MapMode;
};

type Feature = {
  type: "Feature";
  geometry: {
    type: string;
    coordinates: unknown;
  };
  properties: Record<string, any>;
};

type GeoJSONData = {
  type: "FeatureCollection";
  features: Feature[];
};

type NumericRange = {
  min: number;
  max: number;
};

type TypologyLegendItem = {
  label: string;
  color: string;
};

type LegendState =
  | { kind: "housing" }
  | {
      kind: "gentrification";
      typologies: TypologyLegendItem[];
    };

setWorkerUrl(
  new URL(
    "maplibre-gl/dist/maplibre-gl-worker.mjs",
    import.meta.url
  ).toString()
);

// Rows represent housing-price class; columns represent income class.
const BIVARIATE_COLORS: Record<string, string> = {
  low_low: "#C6D9C3",
  low_medium: "#71966D",
  low_high: "#3F684B",
  medium_low: "#F2D58A",
  medium_medium: "#D5A64D",
  medium_high: "#A8793F",
  high_low: "#E9B4A8",
  high_medium: "#D87563",
  high_high: "#A83D43",
};

// Distinct colors are assigned to the actual Typology labels found in the data.
// The same label receives the same color throughout this map session.
const TYPOLOGY_PALETTE = [
  "#7896A8", // muted blue
  "#91A88A", // sage green
  "#C6A36B", // soft ochre
  "#B98782", // dusty rose
  "#9A8BB5", // muted lavender
  "#6F9E98", // soft teal
  "#C58F6E", // muted terracotta
  "#A5A17A", // subdued olive
  "#A99A8C", // warm taupe
  "#8499B8", // slate blue
  "#B18FA6", // dusty mauve
  "#8FA58F", // eucalyptus
];

const NO_DATA_COLOR = "#BDBDBD";

function hasNumericValue(value: unknown): boolean {
  return (
    value !== null &&
    value !== undefined &&
    value !== "" &&
    Number.isFinite(Number(value))
  );
}

function equalIntervalClass(
  value: number,
  minimum: number,
  maximum: number
): "low" | "medium" | "high" {
  if (minimum === maximum) return "low";

  const interval = (maximum - minimum) / 3;

  if (value <= minimum + interval) return "low";
  if (value <= minimum + interval * 2) return "medium";

  return "high";
}

function getNumericRange(
  features: Feature[],
  field: string
): NumericRange {
  const values = features
    .map((feature) => feature.properties[field])
    .filter(hasNumericValue)
    .map(Number);

  if (values.length === 0) {
    throw new Error(`No valid values found for ${field}`);
  }

  return {
    min: Math.min(...values),
    max: Math.max(...values),
  };
}

function getTypologyColorMap(features: Feature[]): Record<string, string> {
  const categories = [
    ...new Set(
      features
        .map((feature) => feature.properties["Typology"])
        .filter(
          (value): value is string =>
            typeof value === "string" && value.trim() !== ""
        )
    ),
  ].sort((a, b) => a.localeCompare(b, undefined, { numeric: true }));

  return Object.fromEntries(
    categories.map((category, index) => [
      category,
      TYPOLOGY_PALETTE[index % TYPOLOGY_PALETTE.length],
    ])
  );
}

function prepareMapData(
  original: GeoJSONData,
  mode: MapMode,
  typologyColors: Record<string, string>
): GeoJSONData {
  const features = original.features.map((feature) => ({
    ...feature,
    properties: { ...feature.properties },
  }));

  if (mode === "gentrification") {
    features.forEach((feature) => {
      const typology = feature.properties["Typology"];

      feature.properties._mapColor =
        typeof typology === "string" && typologyColors[typology]
          ? typologyColors[typology]
          : NO_DATA_COLOR;
    });

    return { type: "FeatureCollection", features };
  }

  const pricePrefix = mode === "sfh" ? "SFH" : "TWOFOUR";
  const price2024Field = `${pricePrefix}_Price_2024`;
  const price2029Field = `${pricePrefix}_Price_2029`;
  const income2024Field = "HH_Med_Inc_E_2024";
  const income2029Field = "HH_Med_Inc_E_2029";

  // Each year and variable receives its own independent equal-width range.
  const price2024Range = getNumericRange(features, price2024Field);
  const price2029Range = getNumericRange(features, price2029Field);
  const income2024Range = getNumericRange(features, income2024Field);
  const income2029Range = getNumericRange(features, income2029Field);

  features.forEach((feature) => {
    const price2024 = feature.properties[price2024Field];
    const price2029 = feature.properties[price2029Field];
    const income2024 = feature.properties[income2024Field];
    const income2029 = feature.properties[income2029Field];

    feature.properties._priceClass2024 = hasNumericValue(price2024)
      ? equalIntervalClass(
          Number(price2024),
          price2024Range.min,
          price2024Range.max
        )
      : "Not available";

    feature.properties._priceClass2029 = hasNumericValue(price2029)
      ? equalIntervalClass(
          Number(price2029),
          price2029Range.min,
          price2029Range.max
        )
      : "Not available";

    feature.properties._incomeClass2024 = hasNumericValue(income2024)
      ? equalIntervalClass(
          Number(income2024),
          income2024Range.min,
          income2024Range.max
        )
      : "Not available";

    feature.properties._incomeClass2029 = hasNumericValue(income2029)
      ? equalIntervalClass(
          Number(income2029),
          income2029Range.min,
          income2029Range.max
        )
      : "Not available";

    // The map fill uses only 2024 price and 2024 income classes.
    if (!hasNumericValue(price2024) || !hasNumericValue(income2024)) {
      feature.properties._bivariateClass = null;
      feature.properties._mapColor = NO_DATA_COLOR;
      return;
    }

    const priceClass2024 = equalIntervalClass(
      Number(price2024),
      price2024Range.min,
      price2024Range.max
    );

    const incomeClass2024 = equalIntervalClass(
      Number(income2024),
      income2024Range.min,
      income2024Range.max
    );

    feature.properties._bivariateClass =
      `${priceClass2024}_${incomeClass2024}`;

    feature.properties._mapColor =
      BIVARIATE_COLORS[feature.properties._bivariateClass] ??
      NO_DATA_COLOR;
  });

  return { type: "FeatureCollection", features };
}

function formatCurrency(value: unknown): string {
  if (!hasNumericValue(value)) return "Not available";

  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 0,
  }).format(Number(value));
}

function formatPercentage(value: unknown): string {
  if (!hasNumericValue(value)) return "Not available";

  return `${Number(value).toFixed(2)}%`;
}

function formatClass(value: unknown): string {
  if (typeof value !== "string" || value === "Not available") {
    return "Not available";
  }

  return value.charAt(0).toUpperCase() + value.slice(1);
}

function formatValueWithClass(value: unknown, className: unknown): string {
  const formattedValue = formatCurrency(value);

  if (formattedValue === "Not available") return formattedValue;

  return `${formattedValue} (${formatClass(className)})`;
}

function escapeHTML(value: unknown): string {
  return String(value ?? "Not available").replace(
    /[&<>"']/g,
    (character) =>
      ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;",
      })[character]!
  );
}

function createTooltip(
  properties: Record<string, any>,
  mode: MapMode
): string {
  const row = (label: string, value: string) =>
    `<div style="display:flex;justify-content:space-between;align-items:flex-start;gap:18px;margin:7px 0;">
      <span style="color:#475569">${label}</span>
      <strong style="color:#172033;text-align:right;font-weight:600">${escapeHTML(value)}</strong>
    </div>`;

  const section = (heading: string) =>
    `<div style="font-weight:700;margin-top:11px;margin-bottom:5px;color:#243F63">${heading}</div>`;

  let content = `
    <div style="min-width:250px;font-family:Arial,sans-serif;font-size:12px;line-height:1.45;color:#172033;">
      <div style="font-size:15px;font-weight:700;color:#243F63;margin-bottom:8px;line-height:1.3;">
        Census Tract ${escapeHTML(properties["TRACT_NAME"])}
      </div>
      ${row("Community Area", properties["Community_Area"] ?? "Not available")}
      ${row("GEOID", properties["GEOID"] ?? "Not available")}
  `;

  if (mode === "sfh" || mode === "twofour") {
    const prefix = mode === "sfh" ? "SFH" : "TWOFOUR";
    const title =
      mode === "sfh" ? "Single-family housing" : "2–4 unit housing";

    content += section(title);

    content += row(
      "Average price (2024)",
      formatValueWithClass(
        properties[`${prefix}_Price_2024`],
        properties["_priceClass2024"]
      )
    );

    content += row(
      "Predicted price (2029)",
      formatValueWithClass(
        properties[`${prefix}_Price_2029`],
        properties["_priceClass2029"]
      )
    );

    content += row(
      "Price change",
      formatPercentage(properties[`${prefix}_Price_Change_Pct`])
    );

    content += section("Median household income");

    content += row(
      "Income (2024)",
      formatValueWithClass(
        properties["HH_Med_Inc_E_2024"],
        properties["_incomeClass2024"]
      )
    );

    content += row(
      "Income (2029)",
      formatValueWithClass(
        properties["HH_Med_Inc_E_2029"],
        properties["_incomeClass2029"]
      )
    );

    content += row(
      "Income change",
      formatPercentage(properties["HH_Med_Inc_Change_Pct"])
    );
  } else {
    content += section("Gentrification");

    content += row(
      "2024 index category",
      properties["Index Category 2024"] ?? "Not available"
    );

    content += row(
      "Change score",
      properties["Change Score"] ?? "Not available"
    );

    content += row(
      "Typology",
      properties["Typology"] ?? "Not available"
    );
  }

  content += "</div>";
  return content;
}

function addCoordinatesToBounds(
  coordinates: unknown,
  bounds: LngLatBounds
) {
  if (!Array.isArray(coordinates)) return;

  if (
    coordinates.length >= 2 &&
    typeof coordinates[0] === "number" &&
    typeof coordinates[1] === "number"
  ) {
    bounds.extend([coordinates[0], coordinates[1]]);
    return;
  }

  coordinates.forEach((item) => addCoordinatesToBounds(item, bounds));
}

function HousingLegend({
  collapsed,
  onToggle,
}: {
  collapsed: boolean;
  onToggle: () => void;
}) {
  const classes = ["low", "medium", "high"] as const;

  return (
    <div
      style={{
        position: "absolute",
        left: 14,
        bottom: 28,
        zIndex: 1,
        width: "min(370px, calc(100% - 28px))",
        padding: "13px 14px",
        borderRadius: 10,
        background: "rgba(255,255,255,0.96)",
        boxShadow: "0 2px 12px rgba(15,23,42,0.18)",
        color: "#172033",
        fontFamily: "Arial, sans-serif",
        fontSize: 11,
      }}
    >
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 10 }}>
        <div style={{ fontWeight: 700, color: "#243F63", fontSize: 13 }}>
          Bivariate classification (2024)
        </div>
        <button
          type="button"
          onClick={onToggle}
          aria-label={collapsed ? "Expand legend" : "Collapse legend"}
          title={collapsed ? "Expand legend" : "Collapse legend"}
          style={{
            border: "none",
            background: "transparent",
            color: "#243F63",
            cursor: "pointer",
            fontSize: 22,
            fontWeight: 700,
            lineHeight: 1,
            padding: "0 4px",
          }}
        >
          {collapsed ? "+" : "−"}
        </button>
      </div>

      {!collapsed && (
        <div style={{ marginTop: 10 }}>
          <div style={{ color: "#475569", marginBottom: 8 }}>
            Rows: housing price · Columns: household income
          </div>
          <div
            style={{
              display: "grid",
              gridTemplateColumns: "84px repeat(3, minmax(0, 1fr))",
              gap: 4,
              alignItems: "stretch",
            }}
          >
            <div />
            {classes.map((className) => (
              <div
                key={`income-${className}`}
                style={{
                  textAlign: "center",
                  fontWeight: 700,
                  color: "#334155",
                  paddingBottom: 3,
                  textTransform: "capitalize",
                }}
              >
                Income {className}
              </div>
            ))}

            {classes.map((priceClass) => (
              <React.Fragment key={`price-row-${priceClass}`}>
                <div
                  style={{
                    display: "flex",
                    flexDirection: "column",
                    justifyContent: "center",
                    fontWeight: 700,
                    color: "#334155",
                    lineHeight: 1.25,
                    textTransform: "capitalize",
                  }}
                >
                  Price {priceClass}
                </div>
                {classes.map((incomeClass) => (
                  <div
                    key={`${priceClass}-${incomeClass}`}
                    title={`Price ${priceClass}; income ${incomeClass}`}
                    style={{
                      background: BIVARIATE_COLORS[`${priceClass}_${incomeClass}`],
                      minHeight: 43,
                      borderRadius: 4,
                      border: "1px solid rgba(36,63,99,0.12)",
                    }}
                  />
                ))}
              </React.Fragment>
            ))}
          </div>

          <div style={{ marginTop: 8, display: "flex", alignItems: "center", gap: 6 }}>
            <span
              style={{
                width: 14,
                height: 14,
                borderRadius: 3,
                background: NO_DATA_COLOR,
                border: "1px solid #94A3B8",
              }}
            />
            <span>No Data</span>
          </div>
        </div>
      )}
    </div>
  );
}

function GentrificationLegend({
  typologies,
  collapsed,
  onToggle,
}: {
  typologies: TypologyLegendItem[];
  collapsed: boolean;
  onToggle: () => void;
}) {
  return (
    <div
      style={{
        position: "absolute",
        left: 14,
        bottom: 28,
        zIndex: 1,
        width: "min(340px, calc(100% - 28px))",
        maxHeight: "min(310px, 48%)",
        overflowY: "auto",
        padding: "13px 14px",
        borderRadius: 10,
        background: "rgba(255,255,255,0.96)",
        boxShadow: "0 2px 12px rgba(15,23,42,0.18)",
        color: "#172033",
        fontFamily: "Arial, sans-serif",
        fontSize: 11,
      }}
    >
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 10 }}>
        <div style={{ fontWeight: 700, color: "#243F63", fontSize: 13 }}>
          Gentrification typology
        </div>
        <button
          type="button"
          onClick={onToggle}
          aria-label={collapsed ? "Expand legend" : "Collapse legend"}
          title={collapsed ? "Expand legend" : "Collapse legend"}
          style={{
            border: "none",
            background: "transparent",
            color: "#243F63",
            cursor: "pointer",
            fontSize: 22,
            fontWeight: 700,
            lineHeight: 1,
            padding: "0 4px",
          }}
        >
          {collapsed ? "+" : "−"}
        </button>
      </div>

      {!collapsed && (
        <div style={{ marginTop: 8 }}>
          {typologies.map((item) => (
            <div
              key={item.label}
              style={{
                display: "flex",
                alignItems: "center",
                gap: 8,
                margin: "6px 0",
              }}
            >
              <span
                style={{
                  flex: "0 0 15px",
                  width: 15,
                  height: 15,
                  borderRadius: 3,
                  background: item.color,
                  border: "1px solid rgba(15,23,42,0.15)",
                }}
              />
              <span>{item.label}</span>
            </div>
          ))}
          <div style={{ display: "flex", alignItems: "center", gap: 8, marginTop: 8, paddingTop: 7, borderTop: "1px solid #E2E8F0" }}>
            <span
              style={{
                flex: "0 0 15px",
                width: 15,
                height: 15,
                borderRadius: 3,
                background: NO_DATA_COLOR,
                border: "1px solid rgba(15,23,42,0.15)",
              }}
            />
            <span>No Data / missing Typology</span>
          </div>
        </div>
      )}
    </div>
  );
}

export default function MapView({ mode }: Props) {
  const mapContainer = useRef<HTMLDivElement | null>(null);
  const [legend, setLegend] = useState<LegendState | null>(null);
  const [legendCollapsed, setLegendCollapsed] = useState(false);

  useEffect(() => {
    if (!mapContainer.current) return;

    setLegend(null);

    const map = new MapLibreMap({
      container: mapContainer.current,
      style:
        "https://basemaps.cartocdn.com/gl/positron-gl-style/style.json",
      center: [-87.65, 41.85],
      zoom: 10,
      minZoom: 8,
      maxZoom: 18,
    });

    map.addControl(new NavigationControl(), "top-right");

    const popup = new Popup({
      closeButton: false,
      closeOnClick: false,
      offset: 12,
      maxWidth: "340px",
      className: "housing-map-popup",
    });

    map.on("load", async () => {
      try {
       const response = await fetch(
  `${process.env.NODE_ENV === "production" ? "/SFH-2to4-Med-Inc-Gentrification" : ""}/data/chicago_housing_tracts.geojson`
);
        if (!response.ok) {
          throw new Error(`GeoJSON error: ${response.status}`);
        }

        const original = (await response.json()) as GeoJSONData;
        const bounds = new LngLatBounds();

        original.features.forEach((feature) => {
          addCoordinatesToBounds(feature.geometry.coordinates, bounds);
        });

        map.fitBounds(bounds, {
          padding: 40,
          maxZoom: 11,
          duration: 0,
        });

        let typologyColors: Record<string, string> = {};

        if (mode === "gentrification") {
          typologyColors = getTypologyColorMap(original.features);
          const typologies = Object.entries(typologyColors).map(
            ([label, color]) => ({ label, color })
          );
          setLegend({ kind: "gentrification", typologies });
        } else {
          setLegend({ kind: "housing" });
        }

        const mapData = prepareMapData(original, mode, typologyColors);

        map.addSource("chicago-tracts", {
          type: "geojson",
          data: mapData as unknown as import("geojson").FeatureCollection,
        });

        map.addLayer({
          id: "tract-fill",
          type: "fill",
          source: "chicago-tracts",
          paint: {
            "fill-color": ["get", "_mapColor"],
            "fill-opacity": 0.65,
          },
        });

        map.addLayer({
          id: "tract-outline",
          type: "line",
          source: "chicago-tracts",
          paint: {
            "line-color": "#34495E",
            "line-width": 0.7,
          },
        });

        map.addLayer({
          id: "tract-hover",
          type: "line",
          source: "chicago-tracts",
          paint: {
            "line-color": "#F59E0B",
            "line-width": 2.5,
          },
          filter: ["==", ["get", "GEOID"], ""],
        });

        map.on("mousemove", "tract-fill", (event) => {
          const feature = event.features?.[0];
          if (!feature) return;

          const geoid = String(feature.properties?.GEOID ?? "");

          map.setFilter("tract-hover", ["==", ["get", "GEOID"], geoid]);
          map.getCanvas().style.cursor = "pointer";

          popup
            .setLngLat(event.lngLat)
            .setHTML(createTooltip(feature.properties ?? {}, mode))
            .addTo(map);
        });

        map.on("mouseleave", "tract-fill", () => {
          map.setFilter("tract-hover", ["==", ["get", "GEOID"], ""]);
          map.getCanvas().style.cursor = "";
          popup.remove();
        });

        console.log("Loaded project tracts:", original.features.length);
        console.log("Active map mode:", mode);
      } catch (error) {
        console.error("Map loading error:", error);
      }
    });

    return () => {
      popup.remove();
      map.remove();
    };
  }, [mode]);

  return (
    <div
      style={{
        position: "relative",
        width: "100%",
        height: "100%",
        minHeight: 600,
      }}
    >
      <div
        ref={mapContainer}
        style={{
          width: "100%",
          height: "100%",
          minHeight: 600,
        }}
      />

      {legend?.kind === "housing" && (
        <HousingLegend
          collapsed={legendCollapsed}
          onToggle={() => setLegendCollapsed((current) => !current)}
        />
      )}

      {legend?.kind === "gentrification" && (
        <GentrificationLegend
          typologies={legend.typologies}
          collapsed={legendCollapsed}
          onToggle={() => setLegendCollapsed((current) => !current)}
        />
      )}
    </div>
  );
}
