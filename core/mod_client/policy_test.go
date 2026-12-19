package main

import (
	"context"
	"testing"
	"time"

	"github.com/libr-forum/Libr/core/libr/moderator"
)

func TestClassify(t *testing.T) {
	t.Setenv("HOME", t.TempDir()) // no API keys: the classifier is unavailable
	for _, tc := range []struct {
		content string
		ok      bool
		defer_  bool
	}{
		{`<img src="data:image/png;base64,AAAA">`, false, true},
		{`<img src='data:image/png;base64,AAAA'>`, false, true},
		{`<img src=data:image/png;base64,AAAA>`, false, true},
		{`<img src="data&#58;image/png;base64,AAAA">`, false, true},
		{`<svg><image href="x.png"/></svg>`, false, true},
		{`<div style="background:url(x.png)">hi</div>`, false, true},
		{"see https://spam.example/x", false, false},
		{"an ordinary sentence", false, true}, // classifier down: a human decides, not auto-approve
	} {
		ok, err := classify(tc.content)
		if ok != tc.ok || (err == moderator.ErrDefer) != tc.defer_ {
			t.Errorf("%q: ok=%v err=%v", tc.content, ok, err)
		}
	}
}

// TestClassifyMedia: media goes to a human even when the text classifier would
// approve it, whatever form it takes (the app displays all of these).
func TestClassifyMedia(t *testing.T) {
	judgeText = func(string) (bool, error) { return true, nil }
	defer func() { judgeText = classifyText }()
	if ok, err := classify("an ordinary sentence"); !ok || err != nil {
		t.Fatalf("text: ok=%v err=%v", ok, err)
	}
	for _, c := range []string{
		`<img src="data:image/png;base64,AAAA">`,
		`<img src='data:image/png;base64,AAAA'>`,
		`<img src=data:image/png;base64,AAAA>`,
		`<img src="data&#58;image/png;base64,AAAA">`,
		`<img src="//203.0.113.7/pixel.png">`,
		`<svg><image href="x.png"/></svg>`,
		`<div style="background:url(x.png)">hi</div>`,
	} {
		if ok, err := classify(c); ok || err != moderator.ErrDefer {
			t.Errorf("%s: ok=%v err=%v, want a human", c, ok, err)
		}
	}
}

// TestClassifyTimeout: a hung classifier defers to a human once the decide deadline
// passes, instead of holding the moderator's decision slot.
func TestClassifyTimeout(t *testing.T) {
	hang := make(chan struct{})
	defer close(hang)
	classifier = func(string) (bool, error) { <-hang; return true, nil }
	defer func() { classifier = classify }()
	ctx, cancel := context.WithTimeout(context.Background(), 10*time.Millisecond)
	defer cancel()
	if _, err := classifyCtx(ctx, "hello"); err != moderator.ErrDefer {
		t.Fatalf("err = %v, want ErrDefer", err)
	}
}
