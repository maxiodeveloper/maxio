// The maxio roadmap: the single source for /roadmap and the teaser on the home page.
// To move a feature, change its status here and deploy; the page follows.

export type Status = "shipped" | "building" | "planned" | "exploring";

export const STATUS_LABEL: Record<Status, string> = {
  shipped: "Shipped",
  building: "Building now",
  planned: "Planned",
  exploring: "Exploring",
};

export const STATUS_ORDER: Status[] = ["shipped", "building", "planned", "exploring"];

export type Feature = {
  title: string;
  body: string;
  status: Status;
  /** App version the feature is aimed at, shown for the current phase only. */
  version?: string;
  /** A short line the feature might say, shown in a grey monospace box. */
  example?: string;
};

export type Phase = {
  key: "A" | "B" | "C" | "D" | "E";
  title: string;
  /** Estimated window, never a promise. */
  when: string;
  status: Status;
  current?: boolean;
  summary: string;
  /** What has to be true before the next phase opens (no internal numbers). */
  opensNext?: string;
  features: Feature[];
};

export const LEAD =
  "maxio grows in five phases. Each phase opens only after the one before it works for real users, so the dates below are estimates, not promises. Everything runs on your own graphics card first.";

export const IN_ALPHA_TODAY = [
  "PC Score and leaderboard",
  "Private AI with memory",
  "Trading desk",
  "Chart reader",
  "Creative studio",
  "Video upscale",
  "On-chain guard",
  "The desktop core",
];

export const PHASES: Phase[] = [
  {
    key: "A",
    title: "Your daily companion",
    when: "Dec 2026 to Feb 2027",
    status: "building",
    current: true,
    summary: "The core starts to understand what you are doing and works for you while you sleep.",
    opensNext: "Alpha testers outside the team use maxio every week for a month, on AMD and NVIDIA cards.",
    features: [
      {
        status: "building",
        version: "0.11",
        title: "A core that sees context",
        body: "Open a chart, a PDF or an exchange and the core offers the right tool with one tap.",
        example: "Read this chart?",
      },
      {
        status: "building",
        version: "0.11",
        title: "Maxio Points",
        body: "Collect points as you use maxio: a chart read, your morning brief, a wallet check. Spend them on extras inside the app. Top-ups with the $MAXIO token on Robinhood Chain open when the token is live.",
        example: "+2 Maxio Points",
      },
      {
        status: "planned",
        version: "0.12",
        title: "Night shift",
        body: "While your PC is idle at night, maxio reads the news and your watchlist and has a report ready at breakfast.",
        example: "Your 06:30 brief is ready.",
      },
      {
        status: "planned",
        version: "0.13",
        title: "Research agent",
        body: "Paste a project link and get a report of what is live today and what is only announced.",
        example: "3 of 9 features are live.",
      },
      {
        status: "planned",
        version: "0.12",
        title: "Spoken answers",
        body: "Ask with F2 and hear the answer, all offline.",
      },
      {
        status: "planned",
        version: "0.11",
        title: "Power meter and daily card",
        body: "See what each task costs in electricity, and share what your GPU did today.",
      },
      {
        status: "exploring",
        version: "0.14",
        title: "Orchestrator and discipline guard",
        body: "One goal, many models: “prepare my trading day”. And a first test of a guard for your own trading rules.",
      },
    ],
  },
  {
    key: "B",
    title: "maxio 1.0 for traders",
    when: "Mar to Jun 2027",
    status: "planned",
    summary: "The first public, signed release.",
    opensNext: "People who install 1.0 are still using it a month later.",
    features: [
      {
        status: "planned",
        title: "Discipline guard",
        body: "Write your rules in plain English. The core turns red before you break one.",
      },
      {
        status: "planned",
        title: "Your own assistants",
        body: "Build a risk manager or a news analyst with its own voice and rules, and share it.",
      },
      {
        status: "planned",
        title: "maxio on your phone",
        body: "Ask your home PC for the brief or a chart read while you are away.",
      },
      {
        status: "planned",
        title: "Bill reader",
        body: "Reads bills and reminds you before they are due. You always pay them yourself.",
      },
      {
        status: "planned",
        title: "Signed installer",
        body: "No Windows warnings, tested on AMD and NVIDIA.",
      },
    ],
  },
  {
    key: "C",
    title: "An app store for your GPU",
    when: "Second half of 2027",
    status: "planned",
    summary:
      "Skills from the community, a smart home that listens to the core, and one assistant that plans the work.",
    opensNext: "The optional Pro plan pays for running maxio, and the community has shipped its own skills.",
    features: [
      {
        status: "planned",
        title: "Skills and agent tools",
        body: "Add skills as simple files; let coding agents on your PC use maxio.",
      },
      {
        status: "planned",
        title: "Smart home",
        body: "Control your home through Home Assistant, privately. Lights turn red when BTC drops.",
      },
      {
        status: "planned",
        title: "Orchestrator",
        body: "Any goal, split across your models and tools. Cloud only when you allow it.",
      },
      {
        status: "planned",
        title: "Fix it, after PC Score",
        body: "Safe one-click tweaks with an undo.",
      },
      {
        status: "planned",
        title: "Skill store and Pro",
        body: "Community skills, and private AI for every device in your home.",
      },
    ],
  },
  {
    key: "D",
    title: "maxio Grid and Earn",
    when: "2028",
    status: "exploring",
    summary:
      "Your PCs, then the maxio community, share heavy jobs. Idle GPUs earn points. Plus strategies written in plain English, and a guard that explains a transaction before you sign it.",
    opensNext: "A rig earns more than the electricity it uses.",
    features: [],
  },
  {
    key: "E",
    title: "Open network",
    when: "2029 and later",
    status: "exploring",
    summary:
      "Apps and agents outside maxio can buy jobs from the Grid with Maxio Points.",
    features: [],
  },
];

export const CLOSING: Array<{ title: string; body: string }> = [
  {
    title: "How we use this page",
    body: "Every change ships with an entry on the download page and a post on X. When a feature moves, its status here changes the same day.",
  },
  {
    title: "Not a promise of income",
    body: "Earn mode is a plan, not a product. Maxio Points and the $MAXIO token are for use inside maxio, not an investment. The core apps are free and run on your own graphics card.",
  },
];

/** The phase marked current, for the rail and the home page teaser. */
export const CURRENT_PHASE = PHASES.find((p) => p.current) ?? PHASES[0];
