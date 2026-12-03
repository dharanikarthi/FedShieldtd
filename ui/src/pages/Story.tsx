import { ReactNode } from "react";
import { Link } from "react-router-dom";
import { Chapters } from "../components/layout";
import { Icon } from "../components/icons";
import {
  FED_STEPS, FedScene, LOCAL_STEPS, LocalScene, PROBLEM_STEPS, ProblemScene, RESULT_STEPS, ResultScene,
  Scene, TODAY_STEPS, TodayScene, WHAT_STEPS, WhatScene,
} from "../components/StoryScenes";

// Numbers: results/nfpc_full.json, results/impact.json, results/theatre.json, results/trust.json, work/rbi_clusters.json

function Say({ children }: { children: ReactNode }) {
  return <div className="rounded-lg border-l-4 border-brand bg-brand/5 px-4 py-2.5 text-[13px] leading-relaxed"><span className="label mr-2">Say this</span>{children}</div>;
}
function Live({ to, label }: { to: string; label: string }) {
  return <Link to={to} className="btn text-xs inline-flex items-center gap-1 shrink-0">Show it live: {label} <Icon name="arrow" size={12} /></Link>;
}
function Page({ k, t, say, links, children }: { k: string; t: string; say: ReactNode; links?: [string, string][]; children: ReactNode }) {
  return (
    <div className="space-y-3">
      <div className="flex items-end gap-3 flex-wrap">
        <div className="flex-1 min-w-0"><div className="label">{k}</div><h2 className="text-xl font-semibold tracking-tight">{t}</h2></div>
        {links?.map(([to, l]) => <Live key={to} to={to} label={l} />)}
      </div>
      {children}
      <Say>{say}</Say>
    </div>
  );
}

export default function Story() {
  return (
    <Chapters chapters={[
      {
        key: "problem", title: "1 · The problem", sub: "Mule money crosses banks; each bank sees one hop", body: (
          <Page k="Problem statement" t="Scam money hops across banks in hours. Each bank sees one ordinary-looking hop."
            say={"Fraud is a network problem, but detection is done bank by bank. By the time anyone connects the hops, the money is gone."}>
            <Scene vb="0 0 1000 430" steps={PROBLEM_STEPS} ms={3400} render={(i) => <ProblemScene i={i} />} />
          </Page>),
      },
      {
        key: "today", title: "2 · What exists today", sub: "Rules, single-bank models, late reporting", body: (
          <Page k="Existing approach" t="Today's three defences, and the wall between banks"
            say={"We are not replacing the bank's rules, model or reporting. FedShield removes the wall: banks learn from each other's mules without sharing customers."}>
            <Scene vb="0 0 1000 420" steps={TODAY_STEPS} ms={3800} render={(i) => <TodayScene i={i} />} />
          </Page>),
      },
      {
        key: "what", title: "3 · What FedShield does", sub: "One shared model, no shared data", body: (
          <Page k="Our solution" t="Banks build one model together; only masked sums ever move"
            say={"Think of a locked box: every bank puts its numbers in, and only the total comes out. The model is built from the totals."}>
            <Scene vb="0 0 1000 420" steps={WHAT_STEPS} ms={3200} render={(i) => <WhatScene i={i} />} />
          </Page>),
      },
      {
        key: "local", title: "4 · Local training", sub: "Raw export → schema → labels → features → model", body: (
          <Page k="Inside one bank" t="How each bank trains its own model, step by step" links={[["/data-processing", "Data processing"], ["/feature-store", "Feature store"]]}
            say={"Most of the work is here: making messy bank data trustworthy. Cleaning the labels plus the pass-through-speed features lifted precision by about two points. But alone, every bank hits a ceiling."}>
            <Scene vb="0 0 1000 420" steps={LOCAL_STEPS} ms={4200} render={(i) => <LocalScene i={i} />} />
          </Page>),
      },
      {
        key: "fed", title: "5 · Local → federated", sub: "All 18 steps, from three local models to one shared model", body: (
          <Page k="Across banks" t="From three local models to one federated model: every step" links={[["/how-it-works", "Training together"], ["/network", "Network health"]]}
            say={"A tree only needs sums to choose a split, never rows. So banks send masked sums, the masks cancel, and the aggregator grows the tree from the network total. Repeat 60 times."}>
            <Scene vb="0 0 1000 470" steps={FED_STEPS} ms={4600} render={(i) => <FedScene i={i} />} />
          </Page>),
      },
      {
        key: "impact", title: "6 · Results and decisions", sub: "Every bank gains, months earlier, rings revealed", body: (
          <Page k="Impact" t="Better for every bank, months earlier, and rings only the network can see" links={[["/results", "What it achieves"], ["/supervision", "Supervisory view"]]}
            say={"Every bank gains, the smallest most. Mules are caught about six months before they would have been flagged, and the supervisor sees rings no single bank can see."}>
            <Scene vb="0 0 1000 430" steps={RESULT_STEPS} ms={4200} render={(i) => <ResultScene i={i} />} />
          </Page>),
      },
    ]} />
  );
}
