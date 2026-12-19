package main

import (
	"context"
	"encoding/json"
	"errors"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"

	"github.com/libr-forum/Libr/core/libr/moderator"
	"github.com/libr-forum/Libr/core/libr/proto"
)

// fakeOllama answers reject when the text or image matches bad, approve otherwise,
// and records which models it was asked.
func fakeOllama(t *testing.T, bad string, models *[]string) *httptest.Server {
	return httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		var req struct {
			Model    string
			Messages []struct {
				Content string
				Images  []string
			}
		}
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
			t.Error(err)
		}
		*models = append(*models, req.Model)
		u := req.Messages[1]
		d, no := "approve", "reject"
		if strings.Contains(req.Messages[0].Content, "was reported") {
			d, no = "keep", "remove"
		}
		if strings.Contains(u.Content, bad) || (len(u.Images) > 0 && u.Images[0] == bad) {
			d = no
		}
		if strings.Contains(u.Content, "garble") {
			_ = json.NewEncoder(w).Encode(map[string]any{"message": map[string]string{"content": "not json"}})
			return
		}
		_ = json.NewEncoder(w).Encode(map[string]any{"message": map[string]string{"content": `{"decision":"` + d + `","reason":"x"}`}})
	}))
}

func TestLLMPolicy(t *testing.T) {
	var models []string
	srv := fakeOllama(t, "BAD", &models)
	defer srv.Close()
	var audit []auditEntry
	c := llmConfig{URL: srv.URL, Model: "text", VisionModel: "vision", Rules: map[string]string{"g": "no BAD"},
		audit: func(e auditEntry) { audit = append(audit, e) }}
	pol := c.policy(srv.Client())
	ask := func(community, content string) (bool, error) {
		return pol(context.Background(), proto.Msg{Community: community, Content: []byte(content)})
	}
	if ok, err := ask("g", "hello"); !ok || err != nil {
		t.Fatalf("clean text: %v %v", ok, err)
	}
	if ok, err := ask("g", "BAD words"); ok || err != nil {
		t.Fatalf("bad text: %v %v", ok, err)
	}
	if len(audit) != 2 || audit[0].Decision != "approve" || audit[0].Text != "" || audit[1].Decision != "reject" || audit[1].Text != "BAD words" {
		t.Fatalf("audit: %+v", audit)
	}
	if ok, err := ask("g", `look <img src="data:image/png;base64,BAD" />`); ok || err != nil {
		t.Fatalf("bad image: %v %v", ok, err)
	}
	models = nil
	if ok, err := ask("g", `<img src="data:image/jpeg;base64,AAAA" />`); !ok || err != nil || len(models) != 1 || models[0] != "vision" {
		t.Fatalf("image-only post: %v %v %v", ok, err, models)
	}
	for _, tc := range []struct{ community, content string }{
		{"other", "hello"},                      // no rules
		{"g", "garble"},                         // unreadable answer
		{"g", `<img src="data:image/png,raw">`}, // image the policy cannot extract
		// media in a form the apps do not write: the desktop app still shows it
		{"g", `<img src='data:image/png;base64,AAAA'>`},
		{"g", `<img src=data:image/png;base64,AAAA>`},
		{"g", `<img src="data&#58;image/png;base64,AAAA">`},
		{"g", `<img src="data:image/png;base64,AAAA" style="background:url(x)">`},
		{"g", `<img src="//203.0.113.7/pixel.png">`},
		{"g", `<svg><image href="x.png"/></svg>`},
	} {
		if ok, err := ask(tc.community, tc.content); ok || !errors.Is(err, moderator.ErrDefer) {
			t.Fatalf("%q in %q: want deferral, got %v %v", tc.content, tc.community, ok, err)
		}
	}
	c.VisionModel = ""
	if ok, err := c.policy(srv.Client())(context.Background(), proto.Msg{Community: "g", Content: []byte(`<img src="data:image/png;base64,AAAA">`)}); ok || !errors.Is(err, moderator.ErrDefer) {
		t.Fatalf("no vision model: want deferral, got %v %v", ok, err)
	}
	srv.Close()
	if ok, err := ask("g", "hello"); ok || !errors.Is(err, moderator.ErrDefer) {
		t.Fatalf("server down: want deferral, got %v %v", ok, err)
	}
}

func TestLLMReport(t *testing.T) {
	var models []string
	srv := fakeOllama(t, "BAD", &models)
	defer srv.Close()
	var audit []auditEntry
	c := llmConfig{URL: srv.URL, Model: "text", VisionModel: "vision", Rules: map[string]string{"g": "no BAD"},
		audit: func(e auditEntry) { audit = append(audit, e) }}
	rp := c.reportPolicy(srv.Client())
	report := func(content, reason string) (bool, error) {
		return rp(context.Background(), proto.Msg{Community: "g", Content: []byte(content)}, reason)
	}
	if rm, err := report("hello", "spam"); rm || err != nil {
		t.Fatalf("clean post: %v %v", rm, err)
	}
	if rm, err := report("hello", "mentions BAD"); !rm || err != nil { // the reason reaches the model
		t.Fatalf("reason ignored: %v %v", rm, err)
	}
	models = nil
	if rm, err := report(`<img src="data:image/png;base64,AAAA">`, "x"); rm || err != nil || models[0] != "vision" {
		t.Fatalf("image report: %v %v %v", rm, err, models)
	}
	for _, content := range []string{
		`<img src='data:image/png;base64,AAAA'>`,                           // another quoting
		`<img src="data:image/png;base64,AAAA" style="background:url(x)">`, // extra attribute
	} {
		if rm, err := report(content, "x"); rm || !errors.Is(err, moderator.ErrDefer) {
			t.Errorf("%s: %v %v, want a human", content, rm, err)
		}
	}
	noVision := llmConfig{URL: srv.URL, Model: "text", Rules: map[string]string{"g": "no BAD"}}.reportPolicy(srv.Client())
	if rm, err := noVision(context.Background(), proto.Msg{Community: "g", Content: []byte(`<img src="data:image/png;base64,AAAA">`)}, "x"); rm || !errors.Is(err, moderator.ErrDefer) {
		t.Errorf("image report without a vision model: %v %v, want a human", rm, err)
	}
	if len(audit) != 3 || audit[1].Kind != "report" || audit[1].Decision != "remove" || audit[1].Report != "mentions BAD" {
		t.Fatalf("audit %+v", audit)
	}
}
