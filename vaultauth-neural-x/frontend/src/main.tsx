import React, { useEffect, useState, lazy, Suspense } from "react";
import { createRoot } from "react-dom/client";
import {
  BrowserRouter,
  Routes,
  Route,
  NavLink,
  Link,
  useLocation,
} from "react-router-dom";
import { Fingerprint, ArrowUpRight, Menu, X } from "lucide-react";
import Home from "./pages/Home";
const Enrollment = lazy(() => import("./pages/Enrollment"));
const Login = lazy(() => import("./pages/Login"));
const Intelligence = lazy(() => import("./pages/Intelligence"));
const Research = lazy(() => import("./pages/Research"));
const Dashboard = lazy(() => import("./pages/Dashboard"));
const Information = lazy(() => import("./pages/Information"));
import { api } from "./services/api";
import "./styles/app.css";
function App() {
  const [status, setStatus] = useState("CHECKING"),
    [menu, setMenu] = useState(false);
  const location = useLocation();
  useEffect(() => {
    window.scrollTo(0, 0);
    setMenu(false);
  }, [location.pathname]);
  useEffect(() => {
    const load = () =>
      api("/health")
        .then((d) => setStatus(d.status))
        .catch(() => setStatus("OFFLINE"));
    void load();
    const t = setInterval(load, 30000);
    return () => clearInterval(t);
  }, []);
  return (
    <>
      <a className="skip-link" href="#main">
        Skip to content
      </a>
      <header className="navbar">
        <Link to="/" className="brand">
          <span className="brand-icon">
            <Fingerprint size={23} />
          </span>
          <strong>
            VaultAuth<span>NEXUS AI</span>
          </strong>
        </Link>
        <button
          className="menu-button quiet"
          aria-label="Toggle navigation"
          aria-expanded={menu}
          onClick={() => setMenu(!menu)}
        >
          {menu ? <X /> : <Menu />}
        </button>
        <nav className={menu ? "open" : ""} aria-label="Main navigation">
          <NavLink to="/" end>
            Overview
          </NavLink>
          <NavLink to="/architecture">Architecture</NavLink>
          <NavLink to="/algorithms">Algorithms</NavLink>
          <NavLink to="/dashboard">Dashboard</NavLink>
          <NavLink to="/security-dashboard">Intelligence</NavLink>
        </nav>
        <Link
          className={"system-pill " + (status === "READY" ? "positive" : "")}
          to="/health"
        >
          <span className="dot" />
          {status === "READY" ? "SYSTEM READY" : status}
        </Link>
        <Link className="nav-cta" to="/login">
          Authenticate <ArrowUpRight size={15} />
        </Link>
      </header>
      <main id="main">
        <Suspense
          fallback={
            <p role="status" className="page-title">
              Loading workspace…
            </p>
          }
        >
          <Routes>
            <Route path="/" element={<Home />} />
            <Route path="/enroll" element={<Enrollment />} />
            <Route path="/login" element={<Login key={location.search} />} />
            <Route path="/dashboard" element={<Dashboard />} />
            <Route path="/analytics" element={<Dashboard />} />
            {[
              "security-dashboard",
              "continuous-auth",
              "model-monitoring",
              "identity-graph",
              "explainability",
              "security-lab",
              "settings/privacy",
              "settings",
            ].map((path) => (
              <Route
                key={path}
                path={"/" + path}
                element={<Intelligence key={path} />}
              />
            ))}
            <Route path="/research" element={<Research />} />
            {["architecture", "algorithms", "health", "privacy"].map((path) => (
              <Route path={"/" + path} key={path} element={<Information />} />
            ))}
            <Route
              path="*"
              element={
                <div className="page-title">
                  <h1>Page not found.</h1>
                  <Link to="/">Return to overview</Link>
                </div>
              }
            />
          </Routes>
        </Suspense>
      </main>
      <footer>
        <Link className="brand" to="/">
          <Fingerprint size={20} />
          <strong>
            VaultAuth<span>NEXUS AI</span>
          </strong>
        </Link>
        <p>MULTIMODAL SECURITY · RESEARCH EDITION</p>
        <Link to="/privacy">Privacy & biometrics ↗</Link>
      </footer>
    </>
  );
}
createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <BrowserRouter>
      <App />
    </BrowserRouter>
  </React.StrictMode>,
);
