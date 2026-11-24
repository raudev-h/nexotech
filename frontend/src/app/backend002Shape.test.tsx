import { render, screen } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";
import App from "./App";
import { API_URL } from "../lib/api";
import { saveSession } from "../features/auth/authStorage";
import { server } from "../test/msw/server";
import {
  MOCK_CREDENTIALS,
  MOCK_PUBLISHED_JOB_OPENING_ID,
  MOCK_TOKEN,
} from "../test/msw/state";

const job = {
  id: MOCK_PUBLISHED_JOB_OPENING_ID,
  title: "Dev React",
  status: "published",
};
const detail = {
  id: "a1",
  job_opening: job,
  candidate_name: "Ana",
  candidate_email: "ana@example.com",
  github_username: "ana",
  repo_analysis_consent: true,
  preferred_language: "es",
  stage: "received",
  declared_skills: [{ slug: "react", name: "React" }],
  rejection_reasons: [],
  rejection_internal_note: null,
  created_at: "2026-11-20T10:00:00Z",
  updated_at: "2026-11-20T10:00:00Z",
};
function signIn() {
  saveSession({
    token: MOCK_TOKEN,
    expiresAt: new Date(Date.now() + 3600e3).toISOString(),
    recruiter: {
      id: "30000000-0000-4000-8000-000000000001",
      email: MOCK_CREDENTIALS.email,
    },
  });
}

/**
 * El backend real aún responde con la forma de 002: sin `analysis_status`,
 * `fit_score`, `verified_profile` ni `ownership_challenge_code` (003/004 no
 * están publicados). Con esas respuestas el panel se quedaba en negro al
 * pintar el estado del análisis (`t(undefined)` en AnalysisStatusBadge).
 */
describe("pantallas con la forma de 002 del backend real", () => {
  it("el listado de postulaciones se pinta", async () => {
    server.use(
      http.get(`${API_URL}/v1/recruiter/job-openings/:id/applications`, () =>
        HttpResponse.json({
          items: [
            {
              id: "a1",
              candidate_name: "Ana",
              created_at: "2026-11-20T10:00:00Z",
              stage: "received",
              github_username: "ana",
            },
          ],
          page: 1,
          page_size: 20,
          total: 1,
        }),
      ),
    );
    signIn();
    window.history.replaceState(
      {},
      "",
      `/panel/jobs/${MOCK_PUBLISHED_JOB_OPENING_ID}/applications`,
    );
    render(<App />);
    expect(await screen.findByText("Ana")).toBeTruthy();
  });
  it("el detalle de una postulación se pinta y no se cae después", async () => {
    server.use(
      http.get(`${API_URL}/v1/recruiter/applications/:id`, () =>
        HttpResponse.json(detail),
      ),
    );
    signIn();
    window.history.replaceState({}, "", `/panel/applications/a1`);
    render(<App />);
    expect(await screen.findByText("ana@example.com")).toBeTruthy();
    await new Promise((r) => setTimeout(r, 1500));
    expect(screen.getByText("ana@example.com")).toBeTruthy();
  });
  it("el seguimiento del candidato se pinta y no se cae después", async () => {
    server.use(
      http.get(`${API_URL}/v1/applications/tracking`, () =>
        HttpResponse.json({
          job_opening: job,
          applied_at: "2026-11-20T10:00:00Z",
          stage: "received",
          declared_skills: [{ slug: "react", name: "React" }],
        }),
      ),
    );
    window.history.replaceState({}, "", `/tracking#tok123`);
    render(<App />);
    expect(await screen.findByText("Dev React")).toBeTruthy();
    await new Promise((r) => setTimeout(r, 1500));
    expect(screen.getByText("Dev React")).toBeTruthy();
  });
});
