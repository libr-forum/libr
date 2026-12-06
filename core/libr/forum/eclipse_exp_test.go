package forum

// Experiment E3 (paper): Sybil DB nodes with IDs ground close to a predictable feed
// index key hide that bucket from readers, while a post fetched by its certificate
// hash survives Sybils placed after the fact. Opt-in: LIBR_EXP=1 LIBR_EXP_OUT=dir.

import (
	"bytes"
	"context"
	"crypto/ed25519"
	"crypto/rand"
	"crypto/sha256"
	"encoding/csv"
	"fmt"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"

	"github.com/libp2p/go-libp2p/core/peer"

	"github.com/libr-forum/Libr/core/libr/dbnode"
	"github.com/libr-forum/Libr/core/libr/internal/testnet"
	"github.com/libr-forum/Libr/core/libr/moderator"
	"github.com/libr-forum/Libr/core/libr/p2p"
	"github.com/libr-forum/Libr/core/libr/proto"
	"github.com/libr-forum/Libr/core/libr/wire"
)

// xorDist is the Kademlia distance between a peer and a key (both SHA-256'd, as kbucket does).
func xorDist(p peer.ID, key proto.Hash) []byte {
	a, b := sha256.Sum256([]byte(p)), sha256.Sum256(key[:])
	out := make([]byte, len(a))
	for i := range a {
		out[i] = a[i] ^ b[i]
	}
	return out
}

// grind mints Ed25519 keys until it has n whose peer IDs are closer to key than every
// peer in honest. It returns the keys and how many it tried.
func grind(key proto.Hash, honest []peer.ID, n int) ([]ed25519.PrivateKey, int) {
	best := xorDist(honest[0], key)
	for _, p := range honest[1:] {
		if d := xorDist(p, key); bytes.Compare(d, best) < 0 {
			best = d
		}
	}
	var out []ed25519.PrivateKey
	tries := 0
	for len(out) < n {
		tries++
		_, k, _ := ed25519.GenerateKey(nil)
		id, _ := proto.PeerIDFor(k.Public().(ed25519.PublicKey))
		pid, _ := peer.Decode(id)
		if bytes.Compare(xorDist(pid, key), best) < 0 {
			out = append(out, k)
		}
	}
	return out, tries
}

// addSybil starts a DB node with key k that stores what it is sent (so writers get
// receipts) but answers index reads, and optionally certificate reads, with nothing.
func (w *world) addSybil(ctx context.Context, k ed25519.PrivateKey, hideGets bool) {
	var relays []peer.AddrInfo
	for _, r := range w.relays {
		relays = append(relays, testnet.AddrInfo(r))
	}
	n, err := testnet.NewNATedHost(ctx, p2p.Config{Key: k, Listen: []string{"/ip4/127.0.0.1/tcp/0"}}, relays, true)
	if err != nil {
		w.t.Fatal(err)
	}
	w.t.Cleanup(func() { n.Close() })
	(&dbnode.Node{Key: k, Sets: w.reg, Store: dbnode.NewMemStore()}).Register(n.Host)
	lim := wire.NewLimiter(1e6, 1e6)
	wire.Handle(n.Host, wire.ProtoIndexGet, lim, func(peer.ID, wire.IndexGetReq) wire.IndexGetResp {
		return wire.IndexGetResp{}
	}, func(err error) wire.IndexGetResp { return wire.IndexGetResp{Err: err.Error()} })
	if hideGets {
		wire.Handle(n.Host, wire.ProtoGet, lim, func(peer.ID, wire.GetReq) wire.GetResp {
			return wire.GetResp{Err: "not found"}
		}, func(err error) wire.GetResp { return wire.GetResp{Err: err.Error()} })
	}
	if err := n.Host.Connect(ctx, testnet.AddrInfo(w.dbs[0].Host)); err != nil {
		w.t.Fatal(err)
	}
	w.dbs = append(w.dbs, n)
	for _, d := range w.dbs {
		<-d.DHT.RefreshRoutingTable()
	}
	<-w.client.DHT.RefreshRoutingTable()
}

// freshAuthor gives the client a new author key: moderators allow one key 0.2 posts/s.
func (w *world) freshAuthor() {
	_, k, _ := ed25519.GenerateKey(nil)
	w.client.Key = k
}

func expOut(t *testing.T, name string) *csv.Writer {
	dir := os.Getenv("LIBR_EXP_OUT")
	if dir == "" {
		dir = t.TempDir()
	}
	f, err := os.Create(filepath.Join(dir, name))
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { f.Close() })
	w := csv.NewWriter(f)
	t.Cleanup(w.Flush)
	return w
}

func TestExpEclipse(t *testing.T) {
	if os.Getenv("LIBR_EXP") == "" {
		t.Skip("experiment; set LIBR_EXP=1")
	}
	const honestDBs, postsPerRound = 16, 5
	w := newWorld(t, 2, honestDBs, moderator.ApproveAll)
	ctx := context.Background()
	var honest []peer.ID
	for _, d := range w.dbs {
		honest = append(honest, d.Host.ID())
	}

	// Target the bucket the posts below will land in (they are made right away).
	bucket := wire.Bucket(time.Now().Unix())
	if time.Now().Unix()-bucket > wire.BucketSeconds-120 {
		t.Skip("too close to a bucket boundary; rerun")
	}
	ikey := wire.IndexKey("general", bucket)
	start := time.Now()
	sybils, tries := grind(ikey, honest, Replicas)
	gr := expOut(t, "e3_grind.csv")
	_ = gr.Write([]string{"honest_nodes", "sybils", "keys_tried", "seconds"})
	_ = gr.Write([]string{fmt.Sprint(honestDBs), fmt.Sprint(Replicas), fmt.Sprint(tries), fmt.Sprintf("%.3f", time.Since(start).Seconds())})

	out := expOut(t, "e3_eclipse.csv")
	_ = out.Write([]string{"sybils", "readers", "posts", "visible"})
	for s := 0; s <= Replicas; s++ {
		if s > 0 {
			w.addSybil(ctx, sybils[s-1], false)
		}
		tag := fmt.Sprintf("round%d-", s)
		for i := 0; i < postsPerRound; i++ {
			w.freshAuthor()
			if _, err := w.submit(fmt.Sprint(tag, i)); err != nil {
				t.Fatalf("s=%d post %d: %v", s, i, err)
			}
		}
		for r := 1; r <= Replicas; r++ {
			w.client.IndexReaders = r
			seen := 0
			for _, c := range w.feed() {
				if strings.HasPrefix(c, tag) {
					seen++
				}
			}
			_ = out.Write([]string{fmt.Sprint(s), fmt.Sprint(r), fmt.Sprint(postsPerRound), fmt.Sprint(seen)})
			t.Logf("sybils=%d readers=%d visible %d/%d", s, r, seen, postsPerRound)
		}
	}

	// Contrast: a post's storage key H(cert) is unknown until the certificate exists, so
	// Sybils can only be placed after the fact. Add them in steps (answering "not
	// found") and try to fetch the post after each step. The DHT lookup returns the 20
	// closest peers, so once 20 Sybils are closer than every replica the reader no longer
	// sees an honest holder.
	w.client.IndexReaders = 0
	time.Sleep(5 * time.Second) // moderators allow one peer 5 requests/s, burst 20
	w.freshAuthor()
	p, err := w.submit("fetched by hash")
	if err != nil {
		t.Fatal(err)
	}
	<-p.Done
	var all []peer.ID
	for _, d := range w.dbs {
		all = append(all, d.Host.ID())
	}
	late, _ := grind(p.Hash, all, 20)
	res := expOut(t, "e3_get.csv")
	_ = res.Write([]string{"late_sybils", "get_ok"})
	added := 0
	for _, step := range []int{4, 8, 12, 16, 19, 20} {
		for ; added < step; added++ {
			w.addSybil(ctx, late[added], true)
		}
		gctx, cancel := context.WithTimeout(ctx, 60*time.Second)
		_, gerr := w.client.Get(gctx, p.Hash)
		cancel()
		_ = res.Write([]string{fmt.Sprint(added), fmt.Sprint(gerr == nil)})
		t.Logf("get by hash with %d late Sybils: err=%v", added, gerr)
	}
}

// TestExpGrindScaling measures how many keys an attacker must generate to place s
// identities closer to a key than every one of N honest nodes, for N up to 10^4 (no
// network: honest IDs are random keys).
func TestExpGrindScaling(t *testing.T) {
	if os.Getenv("LIBR_EXP") == "" {
		t.Skip("experiment; set LIBR_EXP=1")
	}
	out := expOut(t, "e3_scaling.csv")
	_ = out.Write([]string{"honest", "sybils", "trial", "keys_tried"})
	for _, tc := range []struct{ n, trials int }{{16, 200}, {100, 100}, {1000, 30}, {10000, 10}} {
		for trial := 0; trial < tc.trials; trial++ {
			honest := make([]peer.ID, tc.n)
			for i := range honest {
				_, k, _ := ed25519.GenerateKey(nil)
				id, _ := proto.PeerIDFor(k.Public().(ed25519.PublicKey))
				honest[i], _ = peer.Decode(id)
			}
			var key proto.Hash
			_, _ = rand.Read(key[:])
			for _, s := range []int{4} {
				_, tries := grind(key, honest, s)
				_ = out.Write([]string{fmt.Sprint(tc.n), fmt.Sprint(s), fmt.Sprint(trial), fmt.Sprint(tries)})
			}
		}
		out.Flush()
		t.Logf("N=%d done", tc.n)
	}
}

// TestExpGrindRate measures key-grinding throughput, from which the expected cost of
// placing s Sybils ahead of every honest node in an N-node network (about s·N tries)
// is computed.
func TestExpGrindRate(t *testing.T) {
	if os.Getenv("LIBR_EXP") == "" {
		t.Skip("experiment; set LIBR_EXP=1")
	}
	const n = 20000
	start := time.Now()
	for i := 0; i < n; i++ {
		_, k, _ := ed25519.GenerateKey(nil)
		id, _ := proto.PeerIDFor(k.Public().(ed25519.PublicKey))
		pid, _ := peer.Decode(id)
		_ = xorDist(pid, proto.Hash{})
	}
	secs := time.Since(start).Seconds()
	out := expOut(t, "e3_rate.csv")
	_ = out.Write([]string{"keys", "seconds", "keys_per_second_one_core"})
	_ = out.Write([]string{fmt.Sprint(n), fmt.Sprintf("%.3f", secs), fmt.Sprintf("%.0f", n/secs)})
}
