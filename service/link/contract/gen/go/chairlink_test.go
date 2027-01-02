// Round trip between this codec and the chair's C++ one (ECHO: test/record_echo built), both ways, with random,
// cut and damaged input. Hand-written: the rest of this folder is generated.
package chairlink

import (
	"bufio"
	"bytes"
	"encoding/hex"
	"math/rand"
	"os"
	"os/exec"
	"reflect"
	"testing"
)

type echo struct {
	in  *bufio.Writer
	out *bufio.Reader
}

func start(t *testing.T, args ...string) echo {
	path := os.Getenv("ECHO")
	if path == "" {
		t.Skip("ECHO names no C++ echo program")
	}
	c := exec.Command(path, args...)
	in, _ := c.StdinPipe()
	out, _ := c.StdoutPipe()
	c.Stderr = os.Stderr
	if err := c.Start(); err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() {
		in.Close()
		if err := c.Wait(); err != nil {
			t.Error("the C++ side:", err)
		}
	})
	return echo{bufio.NewWriter(in), bufio.NewReaderSize(out, 1<<17)}
}

func (e echo) ask(t *testing.T, b []byte) ([]byte, bool) {
	e.in.WriteString(hex.EncodeToString(b) + "\n")
	e.in.Flush()
	s, err := e.out.ReadString('\n')
	if err != nil {
		t.Fatalf("the C++ side ended on %x: %v", b, err)
	}
	if s == "no\n" {
		return nil, false
	}
	r, _ := hex.DecodeString(s[:len(s)-1])
	return r, true
}

// fill gives every field a random value that the contract allows.
func fill(r *rand.Rand, v reflect.Value) {
	switch v.Kind() {
	case reflect.Struct:
		t := v.Type()
		for i := 0; i < v.NumField(); i++ {
			name := t.Field(i).Name
			f := v.Field(i)
			if f.Kind() == reflect.Array && v.FieldByName(name+"N").IsValid() {
				n := r.Intn(f.Len() + 1)
				for k := 0; k < n; k++ {
					fill(r, f.Index(k))
				}
				v.FieldByName(name + "N").SetInt(int64(n))
				continue
			}
			if len(name) > 1 && name[len(name)-1] == 'N' && v.FieldByName(name[:len(name)-1]).Kind() == reflect.Array {
				continue
			}
			fill(r, f)
		}
	case reflect.Bool:
		v.SetBool(r.Intn(2) == 1)
	case reflect.Uint8: // an enum, or which alternative
		v.SetUint(uint64(r.Intn(3)))
	case reflect.Uint32, reflect.Uint64:
		v.SetUint(r.Uint64() >> (64 - v.Type().Bits()) >> r.Intn(v.Type().Bits()))
	case reflect.Float32:
		v.SetFloat(float64(float32(r.NormFloat64())))
	case reflect.Slice:
		b := make([]byte, r.Intn(33))
		r.Read(b)
		v.SetBytes(b)
	}
}

func random(r *rand.Rand, m *Record) {
	*m = Record{}
	fill(r, reflect.ValueOf(m).Elem())
	m.Body = uint8(RecordBodyHello) + uint8(r.Intn(12))
	if m.Body == RecordBodyRequest {
		m.Request.What = uint8(RequestWhatWish) + uint8(r.Intn(3))
	}
}

func TestBothWays(t *testing.T) {
	cpp := start(t)
	r := rand.New(rand.NewSource(1))
	var m, back Record
	buf := make([]byte, 0, MaxRecord)
	var seeds [][]byte
	for i := 0; i < 4000; i++ {
		random(r, &m)
		b, err := Encode(buf, &m)
		if err != nil {
			t.Fatal(i, err)
		}
		c, ok := cpp.ask(t, b)
		if !ok || !bytes.Equal(b, c) {
			t.Fatalf("%d: Go %x\nC++ %x %v", i, b, c, ok)
		}
		if err := Decode(c, &back, false); err != nil {
			t.Fatal(i, err)
		}
		again, _ := Encode(nil, &back)
		if !bytes.Equal(b, again) {
			t.Fatalf("%d: read back %x\nas %x", i, b, again)
		}
		if len(seeds) < 300 {
			seeds = append(seeds, append([]byte(nil), b...))
		}
	}
	// Cut and damaged input: both take it or both refuse, and when they take it they mean the same.
	took := 0
	for i := 0; i < 30000; i++ {
		b := append([]byte(nil), seeds[r.Intn(len(seeds))]...)
		switch r.Intn(4) {
		case 0:
			b = b[:r.Intn(len(b)+1)]
		case 1:
			for k := r.Intn(3); k >= 0 && len(b) > 0; k-- {
				b[r.Intn(len(b))] ^= byte(1 + r.Intn(255))
			}
		case 2:
			b = append(b, seeds[r.Intn(len(seeds))][:r.Intn(8)]...)
		default:
			b = make([]byte, r.Intn(64))
			r.Read(b)
		}
		var d Record
		err := Decode(b, &d, false)
		c, ok := cpp.ask(t, b)
		if ok != (err == nil) {
			t.Fatalf("%x: Go %v, C++ takes it %v", b, err, ok)
		}
		if ok {
			took++
			g, e := Encode(nil, &d)
			if e != nil || !bytes.Equal(g, c) {
				t.Fatalf("%x: Go %x (%v), C++ %x", b, g, e, c)
			}
		}
	}
	t.Log("damaged records taken by both:", took)
}

func TestNoAllocation(t *testing.T) {
	r := rand.New(rand.NewSource(2))
	m := new(Record)
	random(r, m)
	m.Body = RecordBodyState
	buf := make([]byte, 0, MaxRecord)
	b, err := Encode(buf, m)
	if err != nil {
		t.Fatal(err)
	}
	back := new(Record)
	if n := testing.AllocsPerRun(100, func() {
		x, _ := Encode(buf, m)
		if Decode(x, back, false) != nil {
			t.Fatal("refused")
		}
	}); n != 0 {
		t.Fatal(n, "allocations", len(b))
	}
}

func TestStopIsNotARecord(t *testing.T) {
	var m Record
	if !IsStop([]byte{StopByte}) || Decode([]byte{StopByte}, &m, false) == nil {
		t.Fatal("the stop byte")
	}
}
