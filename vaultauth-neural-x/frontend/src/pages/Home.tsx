import {
  Fingerprint,
  AudioLines,
  ScanLine,
  ShieldCheck,
  KeyRound,
  Activity,
  ArrowUpRight,
  LockKeyhole,
} from "lucide-react";
import { ActionLink } from "../components/UI";
const features = [
  {
    icon: AudioLines,
    title: "Neural voice identity",
    text: "ECAPA-TDNN embeddings capture the characteristics that make your voice yours.",
    tag: "01 / SPEAKER VERIFICATION",
  },
  {
    icon: KeyRound,
    title: "A challenge every time",
    text: "A fresh server-generated phrase. Transcribed, verified, and consumed just once.",
    tag: "02 / CHALLENGE RESPONSE",
  },
  {
    icon: Activity,
    title: "Acoustic liveness checks",
    text: "Signal quality and replay indicators add context to every voice verification.",
    tag: "03 / VOICE LIVENESS",
  },
  {
    icon: ScanLine,
    title: "Your gesture, in motion",
    text: "Temporal hand landmarks and dynamic time warping preserve how you move.",
    tag: "04 / GESTURE BIOMETRICS",
  },
  {
    icon: ShieldCheck,
    title: "Risk, considered together",
    text: "Multiple signals inform risk. Every mandatory gate still has to pass.",
    tag: "05 / RISK INTELLIGENCE",
  },
  {
    icon: LockKeyhole,
    title: "Private by architecture",
    text: "Authenticated encryption protects templates. Raw recordings stay ephemeral.",
    tag: "06 / ENCRYPTED BIOMETRICS",
  },
];
export default function Home() {
  return (
    <>
      <section className="hero">
        <div className="hero-copy">
          <div className="release">
            <span className="dot" /> NEXUS AI <span>/</span> MULTIMODAL
            AUTHENTICATION
          </div>
          <h1>
            Identity is more
            <br />
            than a <span>password.</span>
          </h1>
          <p>
            Voice, face and movement. Fresh challenges, encrypted templates and
            consented session monitoring bring identity signals together.
          </p>
          <div className="actions">
            <ActionLink to="/enroll">Enroll identity</ActionLink>
            <ActionLink to="/login" secondary>
              Authenticate
            </ActionLink>
          </div>
          <div className="hero-foot">
            <ShieldCheck size={15} /> ENCRYPTED TEMPLATES <span>·</span>{" "}
            SERVER-VERIFIED ACCESS
          </div>
        </div>
        <div
          className="identity-visual"
          aria-label="Illustration of multimodal biometric factors"
        >
          <div className="orbit orbit-one" />
          <div className="orbit orbit-two" />
          <div className="orb-grid" />
          <div className="identity-core">
            <Fingerprint size={122} strokeWidth={0.7} />
            <span>NEURAL IDENTITY</span>
          </div>
          <div className="float-card voice-float">
            <AudioLines size={23} />
            <div>
              <small>FACTOR 01</small>
              <strong>Voice signature</strong>
            </div>
            <span className="tiny-bars">▂▅▃▇▅▂</span>
          </div>
          <div className="float-card gesture-float">
            <ScanLine size={23} />
            <div>
              <small>FACTOR 02</small>
              <strong>Dynamic gesture</strong>
            </div>
            <span className="crosshair">⌖</span>
          </div>
          <div className="visual-caption">
            <span className="dot" /> MULTIMODAL VERIFICATION ENGINE
          </div>
        </div>
      </section>
      <div className="protocol-strip">
        <span>THE AUTHENTICATION PROTOCOL</span>
        {["VOICE", "CHALLENGE", "LIVENESS", "GESTURE", "RISK", "ACCESS"].map(
          (s, i) => (
            <div key={s}>
              <span>{String(i + 1).padStart(2, "0")}</span>
              {s}
              {i < 5 && <ArrowUpRight size={13} />}
            </div>
          ),
        )}
      </div>
      <section className="feature-section">
        <div className="section-heading">
          <div>
            <span className="eyebrow">DEFENSE IN DEPTH</span>
            <h2>
              Multiple factors.
              <br />
              One verified identity.
            </h2>
          </div>
          <p>
            Independent checks work together.
            <br />
            No single score gets the final say.
          </p>
        </div>
        <div className="features">
          {features.map(({ icon: Icon, title, text, tag }) => (
            <article className="feature" key={title}>
              <Icon size={24} strokeWidth={1.5} />
              <span className="eyebrow">{tag}</span>
              <h3>{title}</h3>
              <p>{text}</p>
            </article>
          ))}
        </div>
      </section>
      <section className="research-banner">
        <div>
          <span className="eyebrow">BUILT TO BE UNDERSTOOD</span>
          <h2>Security without the black box.</h2>
          <p>
            Explore the algorithms, architecture, and honest limits of biometric
            authentication.
          </p>
        </div>
        <ActionLink to="/architecture" secondary>
          Explore the architecture
        </ActionLink>
      </section>
    </>
  );
}
