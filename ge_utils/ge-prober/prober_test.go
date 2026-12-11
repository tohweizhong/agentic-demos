package main

import (
	"context"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"strings"
	"sync/atomic"
	"testing"
	"time"
)

func TestEvaluateAssertions(t *testing.T) {
	tc := TestCase{
		Assertions: Assertions{
			MustContainKeywords: []string{"policy", "SharePoint"},
			ForbiddenErrors:     []string{"401", "403", "500", "503"},
			MustHaveCitations:   true,
		},
	}

	// 1. Success case
	passed, reasons := EvaluateAssertions(tc, 200, "Here is the SharePoint workplace policy document.", true, "")
	if !passed {
		t.Errorf("expected assertions to pass, failed with: %v", reasons)
	}

	// 2. Missing keyword
	passed, reasons = EvaluateAssertions(tc, 200, "Here is a general document.", true, "")
	if passed {
		t.Errorf("expected failure due to missing keywords, but passed")
	}

	// 3. Forbidden error code in error message
	passed, reasons = EvaluateAssertions(tc, 503, "", false, "HTTP 503: Service Unavailable")
	if passed {
		t.Errorf("expected failure due to HTTP 503, but passed")
	}

	// 4. Zero keyword matching (pure semantic eval)
	tcZeroKeywords := TestCase{
		Assertions: Assertions{
			MustContainKeywords: []string{},
			ForbiddenErrors:     []string{"401", "403", "AUTH_REQUIRED"},
			MustHaveCitations:   true,
		},
	}
	passed, reasons = EvaluateAssertions(tcZeroKeywords, 200, "Any arbitrary synthesized answer.", true, "")
	if !passed {
		t.Errorf("expected assertions to pass with zero keywords, failed with: %v", reasons)
	}
}

func TestEvaluateSLO(t *testing.T) {
	slo := SLOTargets{
		MaxTTFTMs: 3000.0,
		MaxTTLT:   12000.0,
	}

	// Within SLO
	passed, reasons := EvaluateSLO(slo, 1500.0, 8000.0)
	if !passed {
		t.Errorf("expected SLO pass, failed with: %v", reasons)
	}

	// TTFT breach
	passed, reasons = EvaluateSLO(slo, 4500.0, 8000.0)
	if passed {
		t.Errorf("expected TTFT breach, but passed")
	}

	// TTLT breach
	passed, reasons = EvaluateSLO(slo, 1500.0, 15000.0)
	if passed {
		t.Errorf("expected TTLT breach, but passed")
	}
}

func TestRunProberSuite_Concurrent(t *testing.T) {
	var requestCount int32

	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		atomic.AddInt32(&requestCount, 1)
		time.Sleep(10 * time.Millisecond)

		chunks := []StreamAssistChunk{
			{
				Answer: AssistAnswer{
					State: "SUCCEEDED",
					Replies: []ReplyPart{
						{
							GroundedContent: GroundedContent{
								Content: ContentPart{
									Text: "Document found with policy.",
								},
							},
							Citations: []interface{}{"cite-1"},
						},
					},
				},
			},
		}

		w.Header().Set("Content-Type", "application/json")
		_ = json.NewEncoder(w).Encode(chunks)
	}))
	defer server.Close()

	cases := []TestCase{
		{
			ID:            "case-1",
			Title:         "Test 1",
			Subsystem:     "sharepoint",
			Query:         "Find policy",
			GroundingType: "vertex_ai_search",
			SLOTargets:    SLOTargets{MaxTTFTMs: 5000, MaxTTLT: 10000},
			Assertions:    Assertions{MustContainKeywords: []string{"policy"}},
		},
		{
			ID:            "case-2",
			Title:         "Test 2",
			Subsystem:     "web",
			Query:         "Find policy",
			GroundingType: "web_search",
			SLOTargets:    SLOTargets{MaxTTFTMs: 5000, MaxTTLT: 10000},
			Assertions:    Assertions{MustContainKeywords: []string{"policy"}},
		},
	}

	cfg := &Config{
		ProjectID:      "test-proj",
		Location:       "sg",
		EngineID:       "test-engine",
		MaxConcurrency: 2,
		TimeoutSeconds: 5,
	}

	client := NewStreamAssistClient("test-token", 5*time.Second)
	ctx := context.Background()

	report := RunProberSuiteWithURL(ctx, server.URL, cases, cfg, client)
	if report.TotalProbes != 2 {
		t.Errorf("expected 2 total probes, got %d", report.TotalProbes)
	}
	if report.FunctionalPassed != 2 {
		t.Errorf("expected 2 functional passes, got %d", report.FunctionalPassed)
	}
	if atomic.LoadInt32(&requestCount) != 2 {
		t.Errorf("expected 2 HTTP requests dispatched, got %d", requestCount)
	}
}

type mockJudgeClient struct {
	fulfilled bool
	score     int
	reasoning string
}

func (m *mockJudgeClient) EvaluateResponse(ctx context.Context, tc TestCase, responseText string) (*SemanticEvaluation, error) {
	return &SemanticEvaluation{
		JudgeModel:                   "gemini-2.5-flash",
		Fulfilled:                    m.fulfilled,
		Score:                        m.score,
		Reasoning:                    m.reasoning,
		DetectedRefusalOrUnconnected: !m.fulfilled,
		EvaluationLatencyMs:          15.0,
	}, nil
}

func TestRunProberSuiteWithJudge_SemanticScoring(t *testing.T) {
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		chunks := []StreamAssistChunk{
			{
				Answer: AssistAnswer{
					Replies: []ReplyPart{
						{
							GroundedContent: GroundedContent{
								Content: ContentPart{
									Text: "Document found with policy.",
								},
							},
						},
					},
				},
			},
		}
		w.Header().Set("Content-Type", "application/json")
		_ = json.NewEncoder(w).Encode(chunks)
	}))
	defer server.Close()

	cases := []TestCase{
		{
			ID:               "case-1",
			Title:            "SharePoint",
			Subsystem:        "sharepoint",
			Query:            "Find policy",
			GroundingType:    "vertex_ai_search",
			SemanticContract: "Must return policy document",
			SLOTargets:       SLOTargets{MaxTTFTMs: 5000, MaxTTLT: 10000},
			Assertions:       Assertions{MustContainKeywords: []string{"policy"}},
		},
	}

	cfg := &Config{
		ProjectID:      "test-proj",
		Location:       "us-central1",
		EngineID:       "test-engine",
		MaxConcurrency: 1,
		TimeoutSeconds: 5,
		EnableJudge:    true,
		JudgeModel:     "gemini-2.5-flash",
	}

	client := NewStreamAssistClient("test-token", 5*time.Second)
	judge := &mockJudgeClient{fulfilled: true, score: 5, reasoning: "Grounded policy found"}

	report := RunProberSuiteWithJudge(context.Background(), server.URL, cases, cfg, client, nil, judge)
	if report.TotalProbes != 1 {
		t.Fatalf("expected 1 probe, got %d", report.TotalProbes)
	}
	if report.SemanticPassed != 1 {
		t.Errorf("expected 1 semantic pass, got %d", report.SemanticPassed)
	}
	if report.Results[0].SemanticEval == nil {
		t.Fatalf("expected semantic eval attached to result, got nil")
	}
	if !report.Results[0].SemanticEval.Fulfilled || report.Results[0].SemanticEval.Score != 5 {
		t.Errorf("unexpected semantic evaluation: %+v", report.Results[0].SemanticEval)
	}
}

func TestEvaluateAssertions_RejectsUngroundedAndEmptyResponses(t *testing.T) {
	tc := TestCase{
		Assertions: Assertions{
			MustHaveCitations: true,
		},
	}

	// Long hallucinated response without citations must fail.
	passed, reasons := EvaluateAssertions(tc, 200, "The Helicopter Racing League is a fictional business case study with more than thirty characters.", false, "")
	if passed {
		t.Fatalf("expected ungrounded response without citations to fail, but passed")
	}
	if len(reasons) == 0 {
		t.Errorf("expected failure reason for missing citations")
	}

	// Empty 200 OK response must fail even when citations are not required.
	tcNoCite := TestCase{Assertions: Assertions{MustHaveCitations: false}}
	passedEmpty, _ := EvaluateAssertions(tcNoCite, 200, "   \n", false, "")
	if passedEmpty {
		t.Fatalf("expected empty response to fail, but passed")
	}
}

func TestRunProberSuite_TextGroundingMetadataAndFailedState(t *testing.T) {
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		var req StreamAssistRequest
		_ = json.NewDecoder(r.Body).Decode(&req)
		var chunks []StreamAssistChunk
		if strings.Contains(req.Query.Text, "broken") {
			chunks = []StreamAssistChunk{
				{
					Answer: AssistAnswer{
						State: "FAILED",
					},
				},
			}
		} else {
			chunks = []StreamAssistChunk{
				{
					Answer: AssistAnswer{
						State: "SUCCEEDED",
						Replies: []ReplyPart{
							{
								GroundedContent: GroundedContent{
									Content: ContentPart{Text: "FormSG renewal slides found."},
								},
							},
							{
								GroundedContent: GroundedContent{
									TextGroundingMetadata: &TextGroundingMetadata{
										References: []TextGroundingReference{
											{DocumentMetadata: map[string]interface{}{"title": "FormSG.pptx"}},
										},
									},
								},
							},
						},
					},
				},
			}
		}
		w.Header().Set("Content-Type", "application/json")
		_ = json.NewEncoder(w).Encode(chunks)
	}))
	defer server.Close()

	cases := []TestCase{
		{
			ID:            "ok-cited",
			Title:         "Cited",
			Subsystem:     "sharepoint",
			Query:         "Find FormSG",
			GroundingType: "vertex_ai_search",
			Assertions:    Assertions{MustHaveCitations: true},
		},
		{
			ID:            "failed-state",
			Title:         "Broken",
			Subsystem:     "deep_research",
			Query:         "broken query",
			GroundingType: "deep_research_agent",
		},
	}

	cfg := &Config{ProjectID: "p", Location: "global", EngineID: "e", MaxConcurrency: 1, TimeoutSeconds: 5}
	client := NewStreamAssistClient("tok", 5*time.Second)
	report := RunProberSuiteWithURL(context.Background(), server.URL, cases, cfg, client)

	if report.TotalProbes != 2 {
		t.Fatalf("expected 2 probes, got %d", report.TotalProbes)
	}
	if report.FunctionalPassed != 1 {
		t.Fatalf("expected 1 functional pass, got %d", report.FunctionalPassed)
	}
	byID := map[string]ProbeResult{}
	for _, r := range report.Results {
		byID[r.ID] = r
	}
	if !byID["ok-cited"].HasCitations || !byID["ok-cited"].Passed {
		t.Errorf("expected ok-cited to detect textGroundingMetadata citations and pass, got %+v", byID["ok-cited"])
	}
	if byID["failed-state"].Passed {
		t.Errorf("expected failed-state to fail when Answer.State == FAILED, got %+v", byID["failed-state"])
	}
}
