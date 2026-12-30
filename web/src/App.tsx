import { useEffect, useMemo, useState } from "react";

type CaseCard = {
  id: string;
  title: string;
  short: string;
  statement: string;
  expected_outcome: string;
};

type Step = {
  n: number;
  title: string;
  detail: string;
  ok: boolean;
  alert?: boolean;
};

type SimResult = {
  mode_label: string;
  case?: CaseCard & { evidence: string; accepted_terms_hash: string; buyer: string; provider: string };
  material?: {
    accepted_hash: string;
    claimed_hash: string;
    pinned_hash: string;
    directory_mode: string;
    accepted_terms: { clauses: { id: string; title: string; text: string }[]; terms_version?: string };
    claimed_terms: { clauses: { id: string; title: string; text: string }[]; terms_version?: string };
    blocksee?: {
      mode: string;
      ok: boolean;
      computed_hash: string;
      signature?: { status: string; verified: boolean };
    } | null;
  };
  verdict: {
    outcome: string;
    refund_to_agent: number;
    release_to_provider: number;
    accepted_hash_valid: boolean;
    terms_swapped: boolean;
    jury: {
      breached_clause_id: string;
      verbatim_quote: string;
      reasoning: string;
    };
    settlement_reasons?: string[];
  };
  steps?: Step[];
  signature?: { status: string; verified: boolean } | null;
  matched_expectation?: boolean;
};

const NETWORKS = {
  studionet: { label: "Studionet", rpc: "https://studio.genlayer.com/api", chainId: 61999 },
  "studio-next": { label: "Studio Next", rpc: "https://studio-next.genlayer.com/api", chainId: 61997 },
};

const DEFAULT_CONTRACT = "0x4657B33fc48a93f410Cb79162fE682541c595A5d";

export default function App() {
  const [cases, setCases] = useState<CaseCard[]>([]);
  const [activeCase, setActiveCase] = useState("case-b");
  const [result, setResult] = useState<SimResult | null>(null);
  const [visibleStep, setVisibleStep] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [mode, setMode] = useState<"simulation" | "studionet" | "studio-next">("simulation");
  const [contractAddress, setContractAddress] = useState(DEFAULT_CONTRACT);
  const [liveRead, setLiveRead] = useState("");
  const [customOpen, setCustomOpen] = useState(false);
  const [customAccepted, setCustomAccepted] = useState("");
  const [customClaimed, setCustomClaimed] = useState("");
  const [customEvidence, setCustomEvidence] = useState("");
  const [blockseeStatus, setBlockseeStatus] = useState("Checking Blocksee directory…");

  useEffect(() => {
    fetch("/api/cases")
      .then((res) => res.json())
      .then((data) => setCases(data.cases || []))
      .catch((err) => setError(String(err)));
    fetch("/api/deployment")
      .then((res) => res.json())
      .then((data) => {
        if (data.contract_address) setContractAddress(data.contract_address);
      })
      .catch(() => undefined);
    fetch("/api/verify/blocksee")
      .then((res) => res.json())
      .then((data) => {
        if (data.ok) {
          setBlockseeStatus(
            `Blocksee v3 ${data.mode}: hash ${data.computed_hash.slice(0, 18)}… · ES256 ${data.signature?.status}`,
          );
        } else {
          setBlockseeStatus(`Blocksee check failed: ${data.error || data.signature?.reason || "unknown"}`);
        }
      })
      .catch(() => setBlockseeStatus("Blocksee live check unavailable; recorded fixture still works."));
  }, []);

  const current = useMemo(
    () => cases.find((item) => item.id === activeCase),
    [cases, activeCase],
  );

  async function runCase(caseId: string) {
    setBusy(true);
    setError("");
    setResult(null);
    setVisibleStep(0);
    setActiveCase(caseId);
    try {
      if (mode !== "simulation") {
        const response = await fetch("/api/onchain/hearing", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            case_id: caseId,
            network: mode,
            address: contractAddress,
          }),
        });
        const data = await response.json();
        if (!response.ok) {
          throw new Error(
            data.error ||
              "On-chain read failed. Switch to local simulation to hear this case without the chain.",
          );
        }
        setResult(data);
        animateSteps(data.steps?.length || 5);
        return;
      }
      const response = await fetch("/api/simulate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ case_id: caseId, live_blocksee: true }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || "Simulation failed");
      setResult(data);
      animateSteps(data.steps?.length || 5);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  async function runCustom() {
    setBusy(true);
    setError("");
    setResult(null);
    try {
      const response = await fetch("/api/simulate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          accepted_terms_body: customAccepted,
          claimed_terms_body: customClaimed || customAccepted,
          evidence: customEvidence,
          escrow_amount: 100,
        }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || "Custom run failed");
      setResult(data);
      setVisibleStep(5);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  async function readLive() {
    if (!contractAddress.trim()) {
      setError("Enter a deployed contract address before reading Studionet or Studio Next.");
      setLiveRead("");
      return;
    }
    setError("");
    const network = mode === "studio-next" ? "studio-next" : "studionet";
    const response = await fetch("/api/genlayer/read", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        network,
        address: contractAddress,
        function_name: "list_agreements",
        args: [],
      }),
    });
    const data = await response.json();
    setLiveRead(JSON.stringify(data, null, 2));
  }

  function animateSteps(total: number) {
    let step = 0;
    const timer = window.setInterval(() => {
      step += 1;
      setVisibleStep(step);
      if (step >= total) window.clearInterval(timer);
    }, 420);
  }

  const verdict = result?.verdict;
  const refund = verdict?.outcome === "REFUND_AGENT";
  const release = verdict?.outcome === "RELEASE_PROVIDER";

  return (
    <div className="page">
      <header className="top">
        <div className="brand-row">
          <div className="logo-chip light">
            <img src="/logos/internet-court.svg" alt="Internet Court" />
          </div>
          <div className="logo-chip dark">
            <img src="/logos/genlayer.svg" alt="GenLayer" />
          </div>
          <div className="logo-chip light">
            <img src="/logos/blocksee.svg" alt="Blocksee" />
          </div>
        </div>
        <p className="kicker">Internet Court · Partner Demo Lab · Mission 101</p>
        <h1>Which terms did I actually accept?</h1>
        <p className="lede">
          Terms Court pins the Consenti hash an agent accepted, catches a silent terms swap,
          and lets a GenLayer jury quote the clause that was actually in force.
        </p>
        <p className="live-line">{blockseeStatus}</p>
      </header>

      <section className="mode-bar">
        <div>
          <span className="label">Execution mode</span>
          <div className="mode-toggle">
            <button
              className={mode === "simulation" ? "on" : ""}
              onClick={() => {
                setMode("simulation");
                setLiveRead("");
              }}
            >
              Local simulation
            </button>
            <button
              className={mode === "studionet" ? "on" : ""}
              onClick={() => {
                setMode("studionet");
                setResult(null);
                setVisibleStep(0);
                setLiveRead("");
              }}
            >
              Studionet
            </button>
            <button
              className={mode === "studio-next" ? "on" : ""}
              onClick={() => {
                setMode("studio-next");
                setResult(null);
                setVisibleStep(0);
                setLiveRead("");
              }}
            >
              Studio Next
            </button>
          </div>
        </div>
        <div className="mode-note">
          {mode === "simulation" ? (
            <strong>Deterministic local simulation. Zero keys. Not a chain transaction.</strong>
          ) : (
            <span>
              Live RPC {NETWORKS[mode].rpc} · chain {NETWORKS[mode].chainId}. Studionet reads the
              deployed Terms Court at the address below. Local simulation stays available as the
              labeled fallback.
            </span>
          )}
        </div>
        {mode !== "simulation" && (
          <div className="live-controls">
            <input
              value={contractAddress}
              onChange={(event) => setContractAddress(event.target.value)}
              placeholder="0x deployed TermsCourt address"
              aria-invalid={Boolean(error)}
            />
            <button onClick={readLive}>Read recorded agreements</button>
            {error && (
              <p className="inline-error" role="alert">
                {error}
              </p>
            )}
          </div>
        )}
      </section>

      <section className="cases">
        {cases.map((item) => (
          <button
            key={item.id}
            className={`case-card ${activeCase === item.id ? "selected" : ""}`}
            onClick={() => runCase(item.id)}
            disabled={busy}
          >
            <span className="case-short">{item.short}</span>
            <strong>{item.title}</strong>
            <span>{item.statement}</span>
            <span className="case-cta">Click to hear this case</span>
          </button>
        ))}
        <button className="case-card custom" onClick={() => setCustomOpen((value) => !value)}>
          <span className="case-short">Custom</span>
          <strong>Paste your own terms and evidence</strong>
          <span>Hash the accepted body, compare a claimed revision, and settle locally.</span>
        </button>
      </section>

      {customOpen && (
        <section className="custom-panel">
          <textarea
            value={customAccepted}
            onChange={(event) => setCustomAccepted(event.target.value)}
            placeholder="Accepted terms JSON"
          />
          <textarea
            value={customClaimed}
            onChange={(event) => setCustomClaimed(event.target.value)}
            placeholder="Claimed terms JSON (optional)"
          />
          <textarea
            value={customEvidence}
            onChange={(event) => setCustomEvidence(event.target.value)}
            placeholder="Delivery or behavior evidence"
          />
          <button onClick={runCustom} disabled={busy || !customAccepted || !customEvidence}>
            Run custom dispute
          </button>
        </section>
      )}

      <section className="stage">
        <div className="stage-head">
          <div>
            <span className="label">Now hearing</span>
            <h2>{current?.title || "Choose a case"}</h2>
          </div>
          <button className="run" onClick={() => runCase(activeCase)} disabled={busy}>
            {busy ? "Hearing…" : "Run this case"}
          </button>
        </div>

        <ol className="steps">
          {(result?.steps || defaultSteps()).map((step) => (
            <li
              key={step.n}
              className={`${visibleStep >= step.n ? "shown" : ""} ${step.alert ? "alert" : ""} ${
                visibleStep >= step.n && step.ok ? "ok" : ""
              }`}
            >
              <span className="num">{step.n}</span>
              <div>
                <strong>{step.title}</strong>
                <p>{visibleStep >= step.n ? step.detail : "Waiting"}</p>
              </div>
            </li>
          ))}
        </ol>

        {result?.material && visibleStep >= 3 && (
          <div className="hash-grid">
            <HashCard label="Pinned acceptance" value={result.material.pinned_hash} tone="pin" />
            <HashCard label="Accepted document now" value={result.material.accepted_hash} tone="pin" />
            <HashCard
              label="Provider claimed terms"
              value={result.material.claimed_hash}
              tone={verdict?.terms_swapped ? "bad" : "pin"}
            />
          </div>
        )}

        {result?.material && visibleStep >= 4 && (
          <div className="terms-grid">
            <TermsPane
              title={`Accepted ${result.material.accepted_terms.terms_version || "terms"}`}
              clauses={result.material.accepted_terms.clauses}
              highlight={verdict?.jury.breached_clause_id}
            />
            <TermsPane
              title={`Claimed ${result.material.claimed_terms.terms_version || "terms"}`}
              clauses={result.material.claimed_terms.clauses}
              muted={Boolean(verdict?.terms_swapped)}
            />
          </div>
        )}

        {verdict && visibleStep >= 4 && (
          <blockquote className="quote">
            <span className="label">Jury quote from the accepted terms</span>
            <p>
              {verdict.jury.verbatim_quote ||
                "No accepted clause was breached. The delivery matched the pinned terms."}
            </p>
            {verdict.jury.breached_clause_id ? (
              <footer>Clause {verdict.jury.breached_clause_id}</footer>
            ) : (
              <footer>Accepted terms held</footer>
            )}
          </blockquote>
        )}

        {verdict && visibleStep >= 5 && (
          <div className={`verdict ${refund ? "refund" : release ? "release" : "hold"}`}>
            <span className="label">Deterministic settlement</span>
            <h3>{verdict.outcome.replaceAll("_", " ")}</h3>
            <p>
              Refund to agent: {verdict.refund_to_agent} · Release to provider:{" "}
              {verdict.release_to_provider}
            </p>
            <p className="sim-flag">{result?.mode_label}</p>
          </div>
        )}
      </section>

      {liveRead && (
        <pre className="rpc-out">{liveRead}</pre>
      )}
      {error && mode === "simulation" && <p className="error">{error}</p>}

      <footer className="foot">
        Logos: Internet Court (`internetcourt.org/logos/tic-logo-red.svg`), GenLayer Foundation
        brand kit, Blocksee partner mark from `internetcourt.org/partners/blocksee.svg`.
        Consenti terms are published by Blocksee. This demo uses test units only.
      </footer>
    </div>
  );
}

function HashCard({ label, value, tone }: { label: string; value: string; tone: "pin" | "bad" }) {
  return (
    <div className={`hash-card ${tone}`}>
      <span>{label}</span>
      <code>{value}</code>
    </div>
  );
}

function TermsPane({
  title,
  clauses,
  highlight,
  muted,
}: {
  title: string;
  clauses: { id: string; title: string; text: string }[];
  highlight?: string;
  muted?: boolean;
}) {
  return (
    <article className={`terms-pane ${muted ? "muted" : ""}`}>
      <h3>{title}</h3>
      {clauses.map((clause) => (
        <div key={clause.id} className={highlight === clause.id ? "clause hit" : "clause"}>
          <strong>
            {clause.id} · {clause.title}
          </strong>
          <p>{clause.text}</p>
        </div>
      ))}
    </article>
  );
}

function defaultSteps(): Step[] {
  return [
    { n: 1, title: "Agent accepts pinned terms hash", detail: "Choose a case to begin.", ok: false },
    { n: 2, title: "Provider swaps terms or breaches a clause", detail: "", ok: false },
    { n: 3, title: "SHA-256 check", detail: "", ok: false },
    { n: 4, title: "AI jury quotes the accepted clause", detail: "", ok: false },
    { n: 5, title: "Escrow settlement", detail: "", ok: false },
  ];
}
