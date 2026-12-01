
"use client";

import { useState } from "react";
import MapView from "@/components/MapView";

type MapMode = "sfh" | "twofour" | "gentrification";

export default function Home() {
  const [mode, setMode] = useState<MapMode>("sfh");

  return (
    <main style={{ minHeight: "100vh", padding: "24px", background: "#f8fafc" }}>
      <header style={{ marginBottom: "20px" }}>
        <h1
          style={{
            fontSize: "28px",
            fontWeight: 800,
            color: "#243F63",
            textTransform: "uppercase",
            letterSpacing: "0.04em",
            margin: 0,
          }}
        >
          CHICAGO HOUSING ANALYTICS
        </h1>
        <p style={{ color: "#64748b", marginTop: "6px" }}>
          Interactive census tract-level housing analysis
        </p>
      </header>

      <section style={{ marginBottom: "18px" }}>
        <label
          htmlFor="map-mode"
          style={{
            display: "block",
            fontWeight: 600,
            marginBottom: "8px",
            color: "#334155",
          }}
        >
          Select Map
        </label>

        <select
          id="map-mode"
          value={mode}
          onChange={(event) => setMode(event.target.value as MapMode)}
          style={{
            width: "100%",
            maxWidth: "360px",
            padding: "11px 14px",
            border: "1px solid #cbd5e1",
            borderRadius: "8px",
            background: "white",
            color: "#172033",
            fontSize: "15px",
          }}
        >
          <option value="sfh">Single-family housing</option>
          <option value="twofour">2–4 unit housing</option>
          <option value="gentrification">Gentrification</option>
        </select>
      </section>

      <section
        style={{
          width: "100%",
          height: "75vh",
          minHeight: "600px",
          borderRadius: "12px",
          overflow: "hidden",
          border: "1px solid #ddd",
        }}
      >
        <MapView mode={mode} />
      </section>
    </main>
  );
}
