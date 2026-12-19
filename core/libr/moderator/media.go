package moderator

import "regexp"

// mediaRe matches content an app may display as an image or other media rather than
// text: a media tag however its attributes are quoted or entity-encoded, an inline
// style (CSS can load images: background-image: url(...)), or a data:image URI.
var mediaRe = regexp.MustCompile(`(?i)<(img|image|svg|picture|source|video|audio|object|embed|iframe|input)\b|\bstyle\s*=|data:image/`)

// HasMedia reports whether content may display media, so that a moderator sends it to
// a human (or a vision model) instead of judging it as text.
func HasMedia(content string) bool { return mediaRe.MatchString(content) }
