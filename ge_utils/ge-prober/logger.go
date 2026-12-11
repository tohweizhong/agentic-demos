package main

import (
	"bufio"
	"fmt"
	"io"
	"os"
	"strings"
	"sync"
)

// FormatProbeHeader formats the probe header e.g. "[4/4] 🔎 [sharepoint] sharepoint_01".
func FormatProbeHeader(index, total int, groundingType, testCaseID string) string {
	gt := groundingType
	if gt == "" {
		gt = "generic"
	}
	return fmt.Sprintf("[%d/%d] 🔎 [%s] %s", index, total, gt, testCaseID)
}

// FormatQuery formats the query display line.
func FormatQuery(query string) string {
	return fmt.Sprintf("📜 Query: %q", query)
}

// FormatStreamDone formats the stream completion timing banner.
func FormatStreamDone(ttftMs, totalLatencyMs float64) string {
	return fmt.Sprintf("✅ Stream Done (TTFT: %.1f ms | Total: %.1f ms)", ttftMs, totalLatencyMs)
}

// FormatResponseLines splits a raw response into clean, non-empty lines for logging.
func FormatResponseLines(rawResponse string) []string {
	var lines []string
	scanner := bufio.NewScanner(strings.NewReader(rawResponse))
	for scanner.Scan() {
		line := strings.TrimRight(scanner.Text(), " \r\t")
		if strings.TrimSpace(line) != "" {
			lines = append(lines, line)
		}
	}
	return lines
}

// FormatJudgeVerdict formats the LLM judge verdict line.
func FormatJudgeVerdict(eval *SemanticEvaluation) string {
	if eval == nil {
		return ""
	}
	icon := "✅ FULFILLED"
	if !eval.Fulfilled {
		icon = "❌ UNFULFILLED"
	}
	modelStr := eval.JudgeModel
	if modelStr == "" {
		modelStr = "Vertex AI Judge"
	}

	res := fmt.Sprintf("⚖️ Judge Verdict: %s (Score: %d/5 | %s)", icon, eval.Score, modelStr)
	if eval.Reasoning != "" {
		res += fmt.Sprintf("\n   ↳ 💭 %s", eval.Reasoning)
	}
	return res
}

// ProbeTrace holds formatted log lines for a single test probe execution.
type ProbeTrace struct {
	Index          int
	Total          int
	GroundingType  string
	ID             string
	Query          string
	Thoughts       []string
	Response       string
	ErrorMsg       string
	HasCitations   bool
	FailureReasons []string
	TTFTMs         float64
	TotalLatencyMs float64
	SemanticEval   *SemanticEvaluation
}

// NewProbeTrace creates a new trace buffer.
func NewProbeTrace(index, total int, groundingType, id, query string) *ProbeTrace {
	return &ProbeTrace{
		Index:         index,
		Total:         total,
		GroundingType: groundingType,
		ID:            id,
		Query:         query,
	}
}

// AddThought adds a thought/reasoning line to the trace.
func (pt *ProbeTrace) AddThought(thought string) {
	if strings.TrimSpace(thought) != "" {
		pt.Thoughts = append(pt.Thoughts, thought)
	}
}

// SetResponse sets the final complete response.
func (pt *ProbeTrace) SetResponse(resp string) {
	pt.Response = resp
}

// SetError records an HTTP or execution error message.
func (pt *ProbeTrace) SetError(errMsg string) {
	pt.ErrorMsg = strings.TrimSpace(errMsg)
}

// SetVerdict records citation presence and any failure reasons.
func (pt *ProbeTrace) SetVerdict(hasCitations bool, reasons []string) {
	pt.HasCitations = hasCitations
	pt.FailureReasons = reasons
}

// SetTimings sets the TTFT and total latency.
func (pt *ProbeTrace) SetTimings(ttftMs, totalLatencyMs float64) {
	pt.TTFTMs = ttftMs
	pt.TotalLatencyMs = totalLatencyMs
}

// SetSemanticEval sets the judge evaluation.
func (pt *ProbeTrace) SetSemanticEval(eval *SemanticEvaluation) {
	pt.SemanticEval = eval
}

// EmitTo writes the formatted probe trace to an io.Writer.
func (pt *ProbeTrace) EmitTo(w io.Writer) {
	fmt.Fprintln(w, FormatProbeHeader(pt.Index, pt.Total, pt.GroundingType, pt.ID))
	fmt.Fprintln(w, FormatQuery(pt.Query))

	if len(pt.Thoughts) > 0 {
		fmt.Fprintln(w, "💭 Thought:")
		for _, thought := range pt.Thoughts {
			lines := FormatResponseLines(thought)
			for _, l := range lines {
				fmt.Fprintln(w, l)
			}
		}
	}

	if pt.Response != "" {
		fmt.Fprintln(w, "💬 Response:")
		lines := FormatResponseLines(pt.Response)
		for _, l := range lines {
			fmt.Fprintln(w, l)
		}
	}

	if pt.ErrorMsg != "" {
		fmt.Fprintf(w, "❌ Error: %s\n", pt.ErrorMsg)
	}

	fmt.Fprintln(w, FormatStreamDone(pt.TTFTMs, pt.TotalLatencyMs))

	if len(pt.FailureReasons) > 0 {
		fmt.Fprintf(w, "⚠️ Failure Reasons: %s\n", strings.Join(pt.FailureReasons, "; "))
	}

	if pt.SemanticEval != nil {
		fmt.Fprintln(w, FormatJudgeVerdict(pt.SemanticEval))
	}
}

// StreamLogger synchronizes trace printing across multiple concurrent workers.
type StreamLogger struct {
	mu      sync.Mutex
	writer  io.Writer
	verbose bool
}

// NewStreamLogger creates a new StreamLogger.
func NewStreamLogger(w io.Writer, verbose bool) *StreamLogger {
	if w == nil {
		w = os.Stdout
	}
	return &StreamLogger{
		writer:  w,
		verbose: verbose,
	}
}

// EmitTrace atomically outputs a probe trace.
func (sl *StreamLogger) EmitTrace(trace *ProbeTrace) {
	if sl == nil || !sl.verbose || trace == nil {
		return
	}
	sl.mu.Lock()
	defer sl.mu.Unlock()
	trace.EmitTo(sl.writer)
	fmt.Fprintln(sl.writer)
}

// FormatExecutionSummary formats the end-of-run summary banner.
func FormatExecutionSummary(report ProberReport, totalDurationSec float64, outputFile string) string {
	passRate := 0.0
	sloRate := 0.0
	semanticRate := 0.0
	if report.TotalProbes > 0 {
		passRate = float64(report.FunctionalPassed) / float64(report.TotalProbes) * 100.0
		sloRate = float64(report.SLOPassed) / float64(report.TotalProbes) * 100.0
		semanticRate = float64(report.SemanticPassed) / float64(report.TotalProbes) * 100.0
	}

	var sb strings.Builder
	sb.WriteString("================================================================================\n")
	sb.WriteString("📊 TEST SUITE EXECUTION SUMMARY\n")
	sb.WriteString("================================================================================\n")
	sb.WriteString(fmt.Sprintf("Total Test Cases     : %d\n", report.TotalProbes))
	sb.WriteString(fmt.Sprintf("Functional Pass Rate : %d/%d (%.1f%%)\n", report.FunctionalPassed, report.TotalProbes, passRate))
	sb.WriteString(fmt.Sprintf("Semantic Pass Rate   : %d/%d (%.1f%%)\n", report.SemanticPassed, report.TotalProbes, semanticRate))
	sb.WriteString(fmt.Sprintf("SLO Compliance Rate  : %d/%d (%.1f%%)\n", report.SLOPassed, report.TotalProbes, sloRate))
	sb.WriteString(fmt.Sprintf("Total Run Duration   : %.2fs\n", totalDurationSec))
	if outputFile != "" {
		sb.WriteString(fmt.Sprintf("Report Exported To   : %s\n", outputFile))
	}
	sb.WriteString("================================================================================")
	return sb.String()
}

func summarizeReason(reasons []string) string {
	if len(reasons) == 0 {
		return "unknown"
	}
	msg := strings.Join(reasons, "; ")
	msg = strings.Join(strings.Fields(msg), " ")
	if len(msg) > 260 {
		msg = msg[:260] + "..."
	}
	return msg
}

func isProbeOverallPass(res ProbeResult, judgeEnabled bool) bool {
	if !res.Passed {
		return false
	}
	if judgeEnabled && res.SemanticEval != nil && !res.SemanticEval.Fulfilled {
		return false
	}
	return true
}

// FormatSingleLineSummary formats a single Cloud Logging line for Cloud Monitoring email extraction.
func FormatSingleLineSummary(report ProberReport, totalDurationSec float64, judgeEnabled bool) string {
	overallPass := report.FunctionalPassed == report.TotalProbes &&
		(!judgeEnabled || report.SemanticPassed == report.TotalProbes)
	status := "PASS"
	if !overallPass {
		status = "FAIL"
	}

	var probes []string
	for _, r := range report.Results {
		if isProbeOverallPass(r, judgeEnabled) {
			citeTag := "uncited"
			if r.HasCitations {
				citeTag = "cited"
			}
			probes = append(probes, fmt.Sprintf("%s: PASS (%.1fs, %s)", r.ID, r.TotalLatencyMs/1000.0, citeTag))
		} else {
			probes = append(probes, fmt.Sprintf("%s: FAIL (HTTP %d, %s)", r.ID, r.StatusCode, summarizeReason(r.FailureReasons)))
		}
	}

	return fmt.Sprintf(
		"PROBER_DAILY_SUMMARY | status=%s | func=%d/%d | sem=%d/%d | slo=%d/%d | duration=%.1fs | engine=%s | probes=[%s]",
		status,
		report.FunctionalPassed, report.TotalProbes,
		report.SemanticPassed, report.TotalProbes,
		report.SLOPassed, report.TotalProbes,
		totalDurationSec,
		report.EngineID,
		strings.Join(probes, "; "),
	)
}

// FormatSingleLineFailureAlert formats a single-line alert when one or more probes fail.
// Returns empty string when all probes pass.
func FormatSingleLineFailureAlert(report ProberReport, judgeEnabled bool) string {
	var failures []string
	for _, r := range report.Results {
		if !isProbeOverallPass(r, judgeEnabled) {
			failures = append(failures, fmt.Sprintf("%s (HTTP %d): %s", r.ID, r.StatusCode, summarizeReason(r.FailureReasons)))
		}
	}
	if len(failures) == 0 {
		return ""
	}
	return fmt.Sprintf(
		"PROBER_FAILURE_ALERT | failed=%d/%d | project=%s | engine=%s | details=[%s]",
		len(failures), report.TotalProbes, report.ProjectID, report.EngineID, strings.Join(failures, " | "),
	)
}

