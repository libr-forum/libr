package moderator

import "testing"

func TestHasMedia(t *testing.T) {
	media := []string{
		`<img src="data:image/png;base64,AAAA">`,
		`<img src='data:image/png;base64,AAAA'>`,
		`<img src=data:image/png;base64,AAAA>`,
		`<IMG SRC = "data:image/png;base64,AAAA">`,
		`<img src="data&#58;image/png;base64,AAAA">`,
		`<img src="//203.0.113.7/pixel.png">`,
		`<svg><image href="x.png"/></svg>`,
		`<div style="background-image:url(x.png)">hi</div>`,
		`<p style="background:url&#40;x.png)">hi</p>`,
		`<picture><source srcset="x.png"></picture>`,
		`<video poster="x.png"></video>`,
	}
	for _, c := range media {
		if !HasMedia(c) {
			t.Errorf("missed media: %s", c)
		}
	}
	for _, c := range []string{"", "plain text", "<BODY><p>hello <b>world</b></p></BODY>", "an image of a cat", "&lt;img src=x&gt;"} {
		if HasMedia(c) {
			t.Errorf("text taken for media: %s", c)
		}
	}
}
