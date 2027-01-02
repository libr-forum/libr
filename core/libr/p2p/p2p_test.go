package p2p

import (
	"context"
	"crypto/ed25519"
	"fmt"
	"testing"
	"time"

	"github.com/libp2p/go-libp2p"
	"github.com/libp2p/go-libp2p/core/host"
	"github.com/libp2p/go-libp2p/core/network"
	"github.com/libp2p/go-libp2p/core/peer"
	"github.com/libp2p/go-libp2p/p2p/net/swarm"
)

// TestManyPeersBehindOneIP: more than libp2p's default 8 peers sharing one
// non-loopback IP can all connect to the same host. Skipped without such an address.
func TestManyPeersBehindOneIP(t *testing.T) {
	ip := lanIP(t)
	h, err := NewHost(Config{Listen: []string{"/ip4/" + ip + "/tcp/0"}})
	if err != nil {
		t.Fatal(err)
	}
	defer h.Close()
	target := peer.AddrInfo{ID: h.ID(), Addrs: h.Addrs()}
	for i := 0; i < 20; i++ {
		c, err := libp2p.New(libp2p.NoListenAddrs)
		if err != nil {
			t.Fatal(err)
		}
		defer c.Close()
		if err := c.Connect(context.Background(), target); err != nil {
			t.Fatalf("peer %d behind %s: %v", i, ip, err)
		}
	}
	if n := len(h.Network().Peers()); n != 20 {
		t.Fatalf("%d peers connected, want 20", n)
	}
}

func lanIP(t *testing.T) string {
	t.Helper()
	h, err := libp2p.New(libp2p.ListenAddrStrings("/ip4/0.0.0.0/tcp/0"))
	if err != nil {
		t.Fatal(err)
	}
	defer h.Close()
	for _, a := range h.Addrs() {
		if ip, err := a.ValueForProtocol(4); err == nil && ip != "127.0.0.1" {
			return ip
		}
	}
	t.Skip(fmt.Sprint("no non-loopback IPv4 address: ", h.Addrs()))
	return ""
}

// A relay that restarts has forgotten its reservations. A private host may be connected to it again before it
// checks its relays, because it has dialled somebody through it.
func TestPrivateHostReservesAgain(t *testing.T) {
	ctx := context.Background()
	_, key, _ := ed25519.GenerateKey(nil)
	start := func(listen string) host.Host {
		relay, err := NewHost(Config{Key: key, Listen: []string{listen}, RelayService: true}, libp2p.ForceReachabilityPublic())
		if err != nil {
			t.Fatal(err)
		}
		return relay
	}
	relay := start("/ip4/127.0.0.1/tcp/0")
	info := peer.AddrInfo{ID: relay.ID(), Addrs: relay.Addrs()}
	h, err := NewHost(Config{Listen: []string{"/ip4/127.0.0.1/tcp/0"}, Relays: []peer.AddrInfo{info}, Private: true})
	if err != nil {
		t.Fatal(err)
	}
	defer h.Close()
	reachable := func() error {
		other, err := NewHost(Config{Listen: []string{"/ip4/127.0.0.1/tcp/0"}})
		if err != nil {
			t.Fatal(err)
		}
		defer other.Close()
		return other.Connect(ctx, peer.AddrInfo{ID: h.ID(), Addrs: h.Addrs()})
	}
	if err := reachable(); err != nil {
		t.Fatal(err)
	}

	relay.Close()
	relay = start(info.Addrs[0].String())
	defer relay.Close()
	for i := 0; h.Connect(ctx, info) != nil; i++ {
		if i == 50 {
			t.Fatal("no connection to the new relay")
		}
		time.Sleep(200 * time.Millisecond)
	}
	h.(*privateHost).relays.refresh(ctx)
	if err := reachable(); err != nil {
		t.Errorf("after the relay has restarted: %v", err)
	}

	// After failed attempts, libp2p doesn't dial a peer for a while, and says so without trying.
	relay.Close()
	for h.Network().Connectedness(info.ID) == network.Connected {
		time.Sleep(20 * time.Millisecond)
	}
	for range 30 {
		h.Network().(*swarm.Swarm).Backoff().AddBackoff(info.ID, info.Addrs[0])
	}
	back := start(info.Addrs[0].String())
	defer back.Close()
	h.(*privateHost).relays.refresh(ctx)
	if err := reachable(); err != nil {
		t.Errorf("after the relay was away for a while: %v", err)
	}
}
