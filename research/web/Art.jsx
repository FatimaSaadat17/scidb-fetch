import React from "react";
export function Butterfly({ size = 48 }) {
  return (
    <svg
      aria-hidden="true"
      width={size}
      height={size * 0.84}
      viewBox="-53 -44 106 88"
      fill="#ffb7ca"
      stroke="#513734"
      strokeWidth="2.4"
      strokeLinecap="round"
    >
      {[1, -1].map((side) => (
        <g key={side} transform={"scale(" + side + " 1)"}>
          <path d="M2 5C9-19 45-48 49-29Q54-7 33 6C55 25 19 61 3 17Z" />
          <path
            d="M4 6Q21 3 33 6M4 6Q21 -10 32 -14M4 7Q20 15 22 25M1 1Q1-17 12-23"
            fill="none"
          />
          <circle cx="12" cy="-23" r="2" fill="#513734" />
          <ellipse
            cx="38"
            cy="-22"
            rx="4"
            ry="6"
            fill="#fff5da"
            stroke="none"
          />
        </g>
      ))}
      <ellipse cy="10" rx="2.2" ry="13" fill="#513734" />
    </svg>
  );
}
function Flower({ x, y, angle, scale, color }) {
  return (
    <g
      transform={`translate(${x} ${y}) rotate(${angle}) scale(${scale})`}
      stroke="#534735"
      strokeWidth="1.45"
    >
      {Array.from({ length: 11 }, (_, i) => (
        <g
          key={i}
          transform={`rotate(${32.73 * i}) scale(1 ${1 + 0.07 * Math.cos(i * 3)})`}
        >
          <path
            fill={color}
            d="M-5 -8C-17-26 -19-59 -6-58Q-1-64 4-59C18-62 17-31 6-9Z"
          />
          <path d="M0-12L-3-45M4-16L7-36" strokeWidth=".9" opacity=".68" />
        </g>
      ))}
      <circle r="16" fill="#ecc067" />
      {Array.from({ length: 40 }, (_, i) => (
        <circle
          key={i}
          cx={Math.sqrt(i) * 2.2 * Math.cos(i * 2.4)}
          cy={Math.sqrt(i) * 2.2 * Math.sin(i * 2.4)}
          r=".94"
          stroke="none"
          fill="#61452c"
        />
      ))}
    </g>
  );
}
function Leaf({ x, y, a, s }) {
  return (
    <g
      transform={`translate(${x} ${y}) rotate(${a}) scale(${s} ${Math.abs(s)})`}
    >
      <path
        fill="#94a577"
        d="M0 0Q-30 -55 -7 -97Q8 -124 4 -144C43 -91 28 -49 0 0Z"
      />
      <path d="M0 0Q14 -74 5 -124" fill="none" />
      {Array.from({ length: 9 }, (_, i) => (
        <path
          key={i}
          transform={`translate(${4 + 3 * Math.sin(i * 0.4)} ${-26 - i * 9})`}
          d="M0 0q-13 -11 -16 -23M0 0q12 -9 15 -18"
          fill="none"
          strokeWidth=".83"
        />
      ))}
    </g>
  );
}
export function Border({ right = false }) {
  return (
    <svg
      aria-hidden="true"
      className={right ? "border right" : "border"}
      viewBox="0 0 300 490"
      fill="none"
      stroke="#4a5134"
      strokeWidth="2"
      strokeLinecap="round"
    >
      <g transform={right ? "translate(-14 35) rotate(-8 45 480)" : ""}>
        <path d="M40 510Q127 283 80 145M44 508Q91 346 211 304M57 493Q22 372 -8 359M52 471Q156 414 220 452M20 510Q70 339 10 250" />
        <Leaf x={86} y={344} a={32} s={0.96} />
        <Leaf x={95} y={272} a={-46} s={-0.9} />
        <Leaf x={40} y={466} a={-23} s={0.76} />
        <Leaf x={101} y={395} a={77} s={0.88} />
        <Leaf x={69} y={430} a={-21} s={-0.89} />
        <Leaf x={121} y={446} a={126} s={0.72} />
        <Leaf x={26} y={315} a={-25} s={0.64} />
        <Flower
          x={80}
          y={145}
          scale={right ? 1.34 : 1.18}
          angle={12}
          color={right ? "#ffc2cc" : "#fff9dd"}
        />
        <Flower
          x={211}
          y={304}
          scale={0.85}
          angle={-18}
          color={right ? "#fff9dd" : "#ffc2cc"}
        />
        <Flower x={220} y={452} scale={0.43} angle={20} color="#fff8de" />
      </g>
    </svg>
  );
}
export function Flight() {
  return (
    <div className="flight" aria-hidden="true">
      <Butterfly size={66} />
      <svg viewBox="0 0 190 80">
        <path
          d="M3 51C49 87 128 16 85 16C48 16 109 115 184 2"
          fill="none"
          stroke="currentColor"
          strokeDasharray="5 6"
          strokeLinecap="round"
          strokeWidth="1.5"
        />
      </svg>
    </div>
  );
}
