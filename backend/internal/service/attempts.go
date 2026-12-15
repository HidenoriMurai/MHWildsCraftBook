package service

import (
	"net/netip"
	"sync"
	"time"

	"github.com/HidenoriMurai/MHWildsCraftBook/backend/internal/model"
)

type Limited struct{ Wait time.Duration }

func (Limited) Error() string { return "しばらく待ってからログインしてください" }

type loginAttempts struct {
	policy   model.LoginPolicy
	mu       sync.Mutex
	failures map[netip.Addr][]time.Time
	sweepAt  time.Time
}

// Keep the last failure even when earlier attempts age out during a cooldown.
func (l *loginAttempts) prune(ip netip.Addr, now time.Time) time.Duration {
	times := l.failures[ip]
	if len(times) == l.policy.Limit {
		if wait := times[len(times)-1].Add(l.policy.Cooldown).Sub(now); wait > 0 {
			return wait
		}
		times = nil
	}
	for len(times) > 0 && !times[0].Add(l.policy.Window).After(now) {
		times = times[1:]
	}
	if len(times) == 0 {
		delete(l.failures, ip)
	} else {
		l.failures[ip] = times
	}
	return 0
}

func (l *loginAttempts) remaining(ip netip.Addr, now time.Time) time.Duration {
	l.mu.Lock()
	defer l.mu.Unlock()
	if !now.Before(l.sweepAt) {
		for other := range l.failures {
			l.prune(other, now)
		}
		l.sweepAt = now.Add(time.Minute)
	}
	return l.prune(ip, now)
}

func (l *loginAttempts) fail(ip netip.Addr, now time.Time) {
	l.mu.Lock()
	defer l.mu.Unlock()
	if l.failures == nil {
		l.failures = make(map[netip.Addr][]time.Time)
	}
	if l.prune(ip, now) == 0 {
		l.failures[ip] = append(l.failures[ip], now)
	}
}

func (l *loginAttempts) clear(ip netip.Addr) {
	l.mu.Lock()
	defer l.mu.Unlock()
	delete(l.failures, ip)
}
