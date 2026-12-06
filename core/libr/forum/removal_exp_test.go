package forum

// Experiment E4 (paper): a removal lives in the tombstones held by the K nodes of the
// message's feed bucket (and its certificate's replicas). Without re-replication,
// once those nodes leave, anyone holding a copy of the certificate can store and
// index it again on the nodes that are now closest, and readers see it again.
// Opt-in: LIBR_EXP=1 LIBR_EXP_OUT=dir.

import (
	"bytes"
	"context"
	"fmt"
	"os"
	"sort"
	"strings"
	"testing"
	"time"

	"github.com/libr-forum/Libr/core/libr/internal/testnet"
	"github.com/libr-forum/Libr/core/libr/moderator"
	"github.com/libr-forum/Libr/core/libr/proto"
	"github.com/libr-forum/Libr/core/libr/wire"
)

// closestDBs returns the indexes of the n DB nodes closest to key.
func (w *world) closestDBs(key [32]byte, n int) []int {
	idx := make([]int, len(w.dbs))
	for i := range idx {
		idx[i] = i
	}
	sort.Slice(idx, func(a, b int) bool {
		return bytes.Compare(xorDist(w.dbs[idx[a]].Host.ID(), key), xorDist(w.dbs[idx[b]].Host.ID(), key)) < 0
	})
	return idx[:n]
}

func TestExpRemovalChurn(t *testing.T) {
	if os.Getenv("LIBR_EXP") == "" {
		t.Skip("experiment; set LIBR_EXP=1")
	}
	if time.Now().Unix()-wire.Bucket(time.Now().Unix()) > wire.BucketSeconds-180 {
		t.Skip("too close to a bucket boundary; rerun")
	}
	out := expOut(t, "e4_removal.csv")
	_ = out.Write([]string{"trial", "kind", "index_holders_gone", "restore_ok", "readers", "visible_after_reindex"})
	const trials = 3
	removeMe := func(_ context.Context, m proto.Msg, _ string) (bool, error) {
		return strings.Contains(string(m.Content), "to be removed"), nil
	}
	for trial := 0; trial < trials; trial++ {
		for _, kind := range []string{"author", "committee"} {
			for gone := 0; gone <= Replicas; gone++ {
				w := newWorld(t, 2, 16, moderator.ApproveAll, withReport(removeMe))
				ctx, cancel := context.WithTimeout(context.Background(), 3*time.Minute)
				w.freshAuthor()
				p, err := w.submit(fmt.Sprintf("to be removed %d-%d", trial, gone))
				if err != nil {
					t.Fatal(err)
				}
				<-p.Done
				var r *Removed
				if kind == "author" {
					r, err = w.client.Delete(ctx, p.Cert)
				} else {
					r, err = w.client.Report(ctx, p.Cert, "breaks rules")
				}
				if err != nil {
					t.Fatal(err)
				}
				<-r.Done
				if got := strings.Join(w.feed(), "|"); strings.Contains(got, "to be removed") {
					t.Fatalf("visible right after removal: %q", got)
				}
				// The bucket's index nodes leave for good (no re-replication).
				for _, i := range w.closestDBs(indexKeyOf(p.Cert.Msg), Replicas)[:gone] {
					_ = w.dbs[i].Close()
				}
				var alive []*testnet.Node
				for _, d := range w.dbs {
					if len(d.Host.Network().ListenAddresses()) > 0 {
						alive = append(alive, d)
					}
				}
				w.dbs = alive
				for _, d := range w.dbs {
					<-d.DHT.RefreshRoutingTable()
				}
				<-w.client.DHT.RefreshRoutingTable()
				// Anyone with a copy of the certificate stores and indexes it again.
				_, rerr := w.client.finishPost(ctx, p.Cert)
				for _, readers := range []int{2, Replicas} {
					w.client.IndexReaders = readers
					visible := strings.Contains(strings.Join(w.feed(), "|"), "to be removed")
					_ = out.Write([]string{fmt.Sprint(trial), kind, fmt.Sprint(gone), fmt.Sprint(rerr == nil), fmt.Sprint(readers), fmt.Sprint(visible)})
					t.Logf("trial %d %s: %d/%d index holders gone, readers=%d: visible=%v (re-store err %v)", trial, kind, gone, Replicas, readers, visible, rerr)
				}
				w.client.IndexReaders = 0
				cancel()
			}
		}
	}
}
