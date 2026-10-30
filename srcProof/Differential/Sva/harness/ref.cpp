// Reference SVA evaluator on ultimately-constant (lasso) traces.
//
// Semantics follow IEEE 1800-2017 Annex F as read by hand: words may carry a
// suffix of TOP letters (satisfy every Boolean) or BOTTOM letters (satisfy
// none) after a cut; `not', `implies' and implication antecedents flip the
// cut kind; accept_on/disable iff cut with TOP, reject_on cuts with BOTTOM.
// Sequence properties are weak unless written strong(...).
//
// Usage:
//   ref print PROP                -> SVA text
//   ref eval PROP TRACES L        -> per trace: verdict, first failing attempt,
//                                    determination bound (see below)
//   ref gen SEED DEPTH            -> random property s-expression
// PROP is an s-expression (see parse()). TRACES lines: A B C D R X (hex),
// signal s at position p is bit min(p,L) of its pattern; x is 3 bits wide.
//
// Determination bound det(t) of a failing attempt t: least j >= t such that
// the attempt fails on w[0..j] TOP^omega (a definitive finite failure in the
// LRM's weak finite reading). For a top-level `disable iff (b) P', det(t) is
// det of P alone, and the attempt is disabled if b holds anywhere in
// [t, det(t)]. A correct monitor raises its first error at some F with
// t0 <= F <= min det, where t0 is the earliest failing attempt.
#include <bitset>
#include <set>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <map>
#include <memory>
#include <random>
#include <sstream>
#include <string>
#include <tuple>
#include <vector>

static const int HZ = 64;         // property positions are normalised below HZ
static const int HZ2 = 160;       // sequences may run up to here
typedef std::bitset<HZ2 + 2> Ends;  // index e+1 for end e in [-1, HZ2]
static const int INF = 1000000;

struct Node {
    std::string op;
    std::vector<std::shared_ptr<Node>> kids;
    std::vector<int> nums;  // numeric parameters; -1 means $
    std::string atom;
    int id = 0;
};
typedef std::shared_ptr<Node> NP;
static int nextId = 0;

// ---------------- parsing ----------------
struct Lexer {
    std::string s; size_t i = 0;
    void ws() { while (i < s.size() && isspace((unsigned char)s[i])) ++i; }
    std::string tok() {
        ws();
        if (i >= s.size()) throw std::runtime_error("eof");
        if (s[i] == '(' || s[i] == ')') return std::string(1, s[i++]);
        size_t b = i;
        while (i < s.size() && !isspace((unsigned char)s[i]) && s[i] != '(' && s[i] != ')') ++i;
        return s.substr(b, i - b);
    }
    std::string peek() { size_t save = i; auto t = tok(); i = save; return t; }
};
static int num(const std::string& t) { return t == "$" ? -1 : std::stoi(t); }
// arity table: number of leading numeric parameters and child count
static const std::map<std::string, std::pair<int, int>> shape = {
    // booleans
    {"!", {0, 1}}, {"&&", {0, 2}}, {"||", {0, 2}},
    {"x==", {1, 0}}, {"x!=", {1, 0}}, {"x<", {1, 0}},
    {"past", {1, 1}}, {"rose", {0, 1}}, {"fell", {0, 1}}, {"stable", {0, 1}}, {"changed", {0, 1}},
    // sequences
    {"##", {1, 1}}, {"##r", {2, 1}}, {"cat", {1, 2}}, {"catr", {2, 2}},
    {"*", {2, 1}}, {"->", {2, 1}}, {"=", {2, 1}},
    {"thr", {0, 2}}, {"within", {0, 2}}, {"intersect", {0, 2}}, {"sand", {0, 2}}, {"sor", {0, 2}}, {"fm", {0, 1}},
    // properties
    {"strong", {0, 1}}, {"weak", {0, 1}}, {"|->", {0, 2}}, {"|=>", {0, 2}}, {"#-#", {0, 2}}, {"#=#", {0, 2}},
    {"not", {0, 1}}, {"and", {0, 2}}, {"or", {0, 2}}, {"implies", {0, 2}}, {"iff", {0, 2}},
    {"if", {0, 2}}, {"ifelse", {0, 3}},
    {"nexttime", {0, 1}}, {"nexttimen", {1, 1}}, {"s_nexttime", {0, 1}}, {"s_nexttimen", {1, 1}},
    {"always", {0, 1}}, {"alwaysr", {2, 1}}, {"s_alwaysr", {2, 1}},
    {"s_eventually", {0, 1}}, {"eventuallyr", {2, 1}}, {"s_eventuallyr", {2, 1}},
    {"until", {0, 2}}, {"s_until", {0, 2}}, {"until_with", {0, 2}}, {"s_until_with", {0, 2}},
    {"accept_on", {0, 2}}, {"reject_on", {0, 2}}, {"sync_accept_on", {0, 2}}, {"sync_reject_on", {0, 2}},
    {"disable", {0, 2}},
};
static NP parse(Lexer& lx) {
    auto t = lx.tok();
    auto n = std::make_shared<Node>();
    n->id = nextId++;
    if (t != "(") {
        n->op = "atom"; n->atom = t;
        if (t != "a" && t != "b" && t != "c" && t != "d" && t != "r" && t != "x" && t != "1" && t != "0")
            throw std::runtime_error("bad atom " + t);
        return n;
    }
    n->op = lx.tok();
    auto it = shape.find(n->op);
    if (it == shape.end()) throw std::runtime_error("bad op " + n->op);
    for (int k = 0; k < it->second.first; ++k) n->nums.push_back(num(lx.tok()));
    for (int k = 0; k < it->second.second; ++k) n->kids.push_back(parse(lx));
    if (lx.tok() != ")") throw std::runtime_error("expected ) after " + n->op);
    return n;
}

// ---------------- classification ----------------
static bool isBool(const NP& n) {
    static const std::set<std::string> b = {"atom", "!", "&&", "||", "x==", "x!=", "x<", "past", "rose", "fell", "stable", "changed"};
    if (!b.count(n->op)) return false;
    for (auto& k : n->kids) if (!isBool(k)) return false;
    return true;
}
static bool isSeq(const NP& n) {
    static const std::set<std::string> s = {"##", "##r", "cat", "catr", "*", "->", "=", "thr", "within", "intersect", "sand", "sor", "fm"};
    return isBool(n) || s.count(n->op);
}

// ---------------- printing ----------------
static std::string range(int m, int n) {
    if (n == -1) return std::to_string(m) + ":$";
    if (m == n) return std::to_string(m) + ":" + std::to_string(n);
    return std::to_string(m) + ":" + std::to_string(n);
}
static std::string rangeAlways(int m, int n) {  // always/eventually ranges keep m:n form
    if (n == -1) return std::to_string(m) + ":$";
    return std::to_string(m) + ":" + std::to_string(n);
}
static std::string pr(const NP& n);
static std::string P(const NP& n) { return "(" + pr(n) + ")"; }
static std::string pr(const NP& n) {
    const auto& o = n->op; const auto& k = n->kids; const auto& v = n->nums;
    if (o == "atom") return n->atom == "1" ? "1'b1" : n->atom == "0" ? "1'b0" : n->atom;
    if (o == "!") return "!" + P(k[0]);
    if (o == "&&" || o == "||") return P(k[0]) + " " + o + " " + P(k[1]);
    if (o == "x==") return "x == 3'd" + std::to_string(v[0]);
    if (o == "x!=") return "x != 3'd" + std::to_string(v[0]);
    if (o == "x<") return "x < 3'd" + std::to_string(v[0]);
    if (o == "past") return "$past(" + pr(k[0]) + (v[0] == 1 ? std::string() : ", " + std::to_string(v[0])) + ")";
    if (o == "rose" || o == "fell" || o == "stable" || o == "changed") return "$" + o + "(" + pr(k[0]) + ")";
    if (o == "##") return "##" + std::to_string(v[0]) + " " + P(k[0]);
    if (o == "##r") return "##[" + range(v[0], v[1]) + "] " + P(k[0]);
    if (o == "cat") return P(k[0]) + " ##" + std::to_string(v[0]) + " " + P(k[1]);
    if (o == "catr") return P(k[0]) + " ##[" + range(v[0], v[1]) + "] " + P(k[1]);
    if (o == "*") return P(k[0]) + "[*" + range(v[0], v[1]) + "]";
    if (o == "->") return P(k[0]) + "[->" + range(v[0], v[1]) + "]";
    if (o == "=") return P(k[0]) + "[=" + range(v[0], v[1]) + "]";
    if (o == "thr") return P(k[0]) + " throughout " + P(k[1]);
    if (o == "within" || o == "intersect") return P(k[0]) + " " + o + " " + P(k[1]);
    if (o == "sand") return P(k[0]) + " and " + P(k[1]);
    if (o == "sor") return P(k[0]) + " or " + P(k[1]);
    if (o == "fm") return "first_match" + P(k[0]);
    if (o == "strong" || o == "weak") return o + P(k[0]);
    if (o == "|->" || o == "|=>" || o == "#-#" || o == "#=#") return P(k[0]) + " " + o + " " + P(k[1]);
    if (o == "not") return "not " + P(k[0]);
    if (o == "and" || o == "or" || o == "implies" || o == "iff") return P(k[0]) + " " + o + " " + P(k[1]);
    if (o == "if") return "if " + P(k[0]) + " " + P(k[1]);
    if (o == "ifelse") return "if " + P(k[0]) + " " + P(k[1]) + " else " + P(k[2]);
    if (o == "nexttime" || o == "s_nexttime") return o + " " + P(k[0]);
    if (o == "nexttimen") return "nexttime [" + std::to_string(v[0]) + "] " + P(k[0]);
    if (o == "s_nexttimen") return "s_nexttime [" + std::to_string(v[0]) + "] " + P(k[0]);
    if (o == "always") return "always " + P(k[0]);
    if (o == "alwaysr") return "always [" + rangeAlways(v[0], v[1]) + "] " + P(k[0]);
    if (o == "s_alwaysr") return "s_always [" + rangeAlways(v[0], v[1]) + "] " + P(k[0]);
    if (o == "s_eventually") return "s_eventually " + P(k[0]);
    if (o == "eventuallyr") return "eventually [" + rangeAlways(v[0], v[1]) + "] " + P(k[0]);
    if (o == "s_eventuallyr") return "s_eventually [" + rangeAlways(v[0], v[1]) + "] " + P(k[0]);
    if (o == "until" || o == "s_until" || o == "until_with" || o == "s_until_with") return P(k[0]) + " " + o + " " + P(k[1]);
    if (o == "accept_on" || o == "reject_on" || o == "sync_accept_on" || o == "sync_reject_on") return o + P(k[0]) + " " + P(k[1]);
    if (o == "disable") return "disable iff " + P(k[0]) + " " + pr(k[1]);
    throw std::runtime_error("print " + o);
}

// ---------------- traces ----------------
struct Trace {
    unsigned long A, B, C, D, R; unsigned long long X; int L;
    int bit(unsigned long p, int pos) const { return (p >> std::min(pos, L)) & 1; }
    int sig(const std::string& s, int pos) const {
        if (pos < 0) return 0;  // $past before time 0: zero (EBMC and veval convention)
        if (s == "a") return bit(A, pos);
        if (s == "b") return bit(B, pos);
        if (s == "c") return bit(C, pos);
        if (s == "d") return bit(D, pos);
        if (s == "r") return bit(R, pos);
        if (s == "x") return (X >> (3 * std::min(pos, L))) & 7;
        if (s == "1") return 1;
        if (s == "0") return 0;
        throw std::runtime_error("sig");
    }
};

// A word: the trace up to (excluding) cut, then TOP (kind 1) or BOTTOM
// (kind 2) letters forever. cut = INF means no cut.
struct Word { int cut; int kind; };
static Word flip(Word w) { if (w.kind == 1) w.kind = 2; else if (w.kind == 2) w.kind = 1; return w; }

struct Eval {
    const Trace& tr;
    std::map<std::tuple<int, int, int, int>, Ends> seqMemo;
    std::map<std::tuple<int, int, int, int>, bool> propMemo;
    explicit Eval(const Trace& t) : tr(t) {}

    // value of a Boolean term at a real position (integer, for x compares)
    long val(const NP& n, int p) {
        const auto& o = n->op;
        if (o == "atom") return tr.sig(n->atom, p);
        if (o == "!") return !val(n->kids[0], p);
        if (o == "&&") return val(n->kids[0], p) && val(n->kids[1], p);
        if (o == "||") return val(n->kids[0], p) || val(n->kids[1], p);
        if (o == "x==") return tr.sig("x", p) == n->nums[0];
        if (o == "x!=") return tr.sig("x", p) != n->nums[0];
        if (o == "x<") return tr.sig("x", p) < n->nums[0];
        if (o == "past") return p - n->nums[0] < 0 ? 0 : val(n->kids[0], p - n->nums[0]);
        long now = val(n->kids[0], p), before = p - 1 < 0 ? 0 : val(n->kids[0], p - 1);
        if (o == "rose") return (now & 1) && !(before & 1);
        if (o == "fell") return !(now & 1) && (before & 1);
        if (o == "stable") return now == before;
        if (o == "changed") return now != before;
        throw std::runtime_error("val " + o);
    }
    bool boolAt(const NP& n, int p, Word w) {
        if (p >= w.cut) return w.kind == 1;
        return val(n, p) != 0;
    }

    // ends of sequence n starting at i on word w; bit e+1 set iff match [i..e]
    Ends ends(const NP& n, int i, Word w) {
        if (i > HZ2) return Ends();
        auto key = std::make_tuple(n->id, i, w.cut, w.kind);
        auto f = seqMemo.find(key);
        if (f != seqMemo.end()) return f->second;
        Ends r;
        const auto& o = n->op; const auto& k = n->kids; const auto& v = n->nums;
        if (isBool(n)) {
            if (i <= HZ2 && boolAt(n, i, w)) r.set(i + 1);
        } else if (o == "##" || o == "##r") {
            int m = v[0], M = o == "##" ? v[0] : (v[1] == -1 ? HZ2 : v[1]);
            for (int d = m; d <= M && i + d <= HZ2; ++d) r |= ends(k[0], i + d, w);
        } else if (o == "cat" || o == "catr") {
            int m = v[0], M = o == "cat" ? v[0] : (v[1] == -1 ? HZ2 : v[1]);
            Ends first = ends(k[0], i, w);
            for (int e = i - 1; e <= HZ2; ++e) {
                if (!first.test(e + 1)) continue;
                for (int d = m; d <= M; ++d) {
                    if (d == 0) {
                        // fusion: both sides non-empty, overlapping at e
                        if (e < i) continue;
                        Ends second = ends(k[1], e, w);
                        second.reset(e);  // drop empty match of rhs (end e-1)
                        r |= second;
                    } else {
                        int s = e + d;
                        if (s > HZ2) break;
                        r |= ends(k[1], s, w);
                    }
                }
            }
        } else if (o == "*") {
            // repetition: r[*0] empty; r[*j] = r ##1 r ... ; union over j in [m, M]
            int m = v[0], M = v[1] == -1 ? HZ2 : v[1];
            Ends cur; cur.set(i);  // zero repetitions: end i-1
            if (m == 0) r |= cur;
            for (int j = 1; j <= M; ++j) {
                Ends nxt;
                for (int e = i - 1; e <= HZ2; ++e) if (cur.test(e + 1) && e + 1 <= HZ2) nxt |= ends(k[0], e + 1, w);
                if (nxt == cur && j > m) break;
                cur = nxt;
                if (j >= m) r |= cur;
                if (cur.none()) break;
                if (j > HZ2) break;
            }
        } else if (o == "->" || o == "=") {
            // b[->m:M] = (!b[*0:$] ##1 b)[*m:M]; b[=m:M] = b[->m:M] ##1 !b[*0:$].
            // Counted over positions; a TOP letter may act as b or as !b, a
            // BOTTOM letter as neither.
            int m = v[0], M = v[1] == -1 ? HZ2 : v[1];
            std::vector<char> live(M + 2, 0);
            live[0] = 1;
            if (o == "=" && m == 0) r.set(i);  // empty match
            for (int p = i; p <= HZ2; ++p) {
                bool top = p >= w.cut && w.kind == 1, bot = p >= w.cut && w.kind == 2;
                bool hit = !bot && (top || val(k[0], p) != 0);
                bool miss = !bot && (top || val(k[0], p) == 0);
                std::vector<char> nxt(M + 2, 0);
                bool any = false;
                for (int c = 0; c <= M; ++c) {
                    if (!live[c]) continue;
                    if (hit && c + 1 <= M) { nxt[c + 1] = 1; any = true; if (c + 1 >= m) r.set(p + 1); }
                    if (miss) { nxt[c] = 1; any = true; if (o == "=" && c >= m && (c >= 1 || m == 0)) r.set(p + 1); }
                }
                live = nxt;
                if (!any) break;
            }
        } else if (o == "thr") {
            Ends s = ends(k[1], i, w);
            for (int e = i - 1; e <= HZ2; ++e) {
                if (!s.test(e + 1)) continue;
                bool ok = true;
                for (int p = i; p <= e && ok; ++p) ok = boolAt(k[0], p, w);
                if (ok) r.set(e + 1);
            }
        } else if (o == "within") {
            Ends outer = ends(k[1], i, w);
            for (int e = i - 1; e <= HZ2; ++e) {
                if (!outer.test(e + 1)) continue;
                bool ok = false;
                for (int s = i; s <= e + 1 && !ok; ++s) {
                    Ends inner = ends(k[0], s, w);
                    for (int f = s - 1; f <= e && !ok; ++f) if (inner.test(f + 1)) ok = true;
                }
                if (ok) r.set(e + 1);
            }
        } else if (o == "intersect") {
            r = ends(k[0], i, w) & ends(k[1], i, w);
        } else if (o == "sor") {
            r = ends(k[0], i, w) | ends(k[1], i, w);
        } else if (o == "sand") {
            Ends x = ends(k[0], i, w), y = ends(k[1], i, w);
            for (int e = i - 1; e <= HZ2; ++e) {
                if (!x.test(e + 1)) continue;
                for (int f = i - 1; f <= HZ2; ++f) if (y.test(f + 1)) r.set(std::max(e, f) + 1);
            }
        } else if (o == "fm") {
            Ends x = ends(k[0], i, w);
            for (int e = i - 1; e <= HZ2; ++e) if (x.test(e + 1)) { r.set(e + 1); break; }
        } else throw std::runtime_error("ends " + o);
        seqMemo[key] = r;
        return r;
    }

    static int norm(int p, Word w) {
        if (p >= w.cut) return w.cut;
        if (w.cut == INF && p >= HZ - 1) return HZ - 1;
        return p;
    }
    bool strongSeq(const NP& s, int i, Word w) {
        Ends e = ends(s, i, w);
        for (int x = i; x <= HZ2; ++x) if (e.test(x + 1)) return true;  // non-empty match
        return false;
    }
    bool weakSeq(const NP& s, int i, Word w) {
        if (strongSeq(s, i, w)) return true;
        if (i >= w.cut) return w.kind == 1 ? true : false;
        int top = w.cut == INF ? std::min(i + 70, HZ2 - 20) : std::min(w.cut, i + 70);
        for (int j = i; j < top; ++j)
            if (!strongSeq(s, i, Word{j + 1, 1})) return false;
        if (w.cut != INF) return strongSeq(s, i, w);
        return true;
    }

    bool holds(const NP& n, int i, Word w) {
        i = norm(i, w);
        auto key = std::make_tuple(n->id, i, w.cut, w.kind);
        auto f = propMemo.find(key);
        if (f != propMemo.end()) return f->second;
        bool r = compute(n, i, w);
        propMemo[key] = r;
        return r;
    }
    // positions quantified "forever" from i: i .. the last distinct one
    int last(int i, Word w) { return w.cut == INF ? std::max(i, HZ - 1) : std::max(i, w.cut); }

    bool compute(const NP& n, int i, Word w) {
        const auto& o = n->op; const auto& k = n->kids; const auto& v = n->nums;
        if (isSeq(n)) return weakSeq(n, i, w);
        if (o == "strong") return strongSeq(k[0], i, w);
        if (o == "weak") return weakSeq(k[0], i, w);
        if (o == "|->" || o == "|=>") {
            Ends e = ends(k[0], i, flip(w));  // antecedent on the flipped word
            int shift = o == "|=>" ? 1 : 0;
            for (int x = i; x <= HZ2; ++x)
                if (e.test(x + 1) && !holds(k[1], x + shift, w)) return false;
            return true;
        }
        if (o == "#-#" || o == "#=#") {
            Ends e = ends(k[0], i, w);
            int shift = o == "#=#" ? 1 : 0;
            for (int x = i; x <= HZ2; ++x)
                if (e.test(x + 1) && holds(k[1], x + shift, w)) return true;
            return false;
        }
        if (o == "not") return !holds(k[0], i, flip(w));
        if (o == "and") return holds(k[0], i, w) && holds(k[1], i, w);
        if (o == "or") return holds(k[0], i, w) || holds(k[1], i, w);
        if (o == "implies") return !holds(k[0], i, flip(w)) || holds(k[1], i, w);
        if (o == "iff") return (!holds(k[0], i, flip(w)) || holds(k[1], i, w)) && (!holds(k[1], i, flip(w)) || holds(k[0], i, w));
        if (o == "if" || o == "ifelse") {
            // (b |-> P) and (!b |-> Q), antecedents on the flipped word
            bool c = boolAt(k[0], i, flip(w));
            bool nc = i >= flip(w).cut ? flip(w).kind == 1 : !val(k[0], i);
            bool ok = (!c || holds(k[1], i, w));
            if (o == "ifelse") ok = ok && (!nc || holds(k[2], i, w));
            return ok;
        }
        if (o == "nexttime" || o == "s_nexttime") return holds(k[0], i + 1, w);
        if (o == "nexttimen" || o == "s_nexttimen") return holds(k[0], i + v[0], w);
        if (o == "always") { for (int p = i; p <= last(i, w); ++p) if (!holds(k[0], p, w)) return false; return true; }
        if (o == "alwaysr" || o == "s_alwaysr") {
            int hi = v[1] == -1 ? last(i + v[0], w) : i + v[1];
            for (int p = i + v[0]; p <= hi; ++p) if (!holds(k[0], p, w)) return false;
            return true;
        }
        if (o == "s_eventually") { for (int p = i; p <= last(i, w); ++p) if (holds(k[0], p, w)) return true; return false; }
        if (o == "eventuallyr" || o == "s_eventuallyr") {
            int hi = v[1] == -1 ? last(i + v[0], w) : i + v[1];
            for (int p = i + v[0]; p <= hi; ++p) if (holds(k[0], p, w)) return true;
            return false;
        }
        if (o == "until" || o == "s_until" || o == "until_with" || o == "s_until_with") {
            bool with = o.find("with") != std::string::npos, strong = o[0] == 's';
            for (int p = i; p <= last(i, w); ++p) {
                if (holds(k[1], p, w)) return !with || holds(k[0], p, w);
                if (!holds(k[0], p, w)) return false;
            }
            return !strong;  // q never: weak forms hold when p holds forever
        }
        if (o == "accept_on" || o == "sync_accept_on" || o == "disable") {
            if (holds(k[1], i, w)) return true;
            for (int j = i; j < std::min(w.cut, std::min(i + 70, HZ2 - 20)); ++j)
                if (boolAt(k[0], j, w) && holds(k[1], i, Word{j, 1})) return true;
            return false;
        }
        if (o == "reject_on" || o == "sync_reject_on") {
            if (!holds(k[1], i, w)) return false;
            for (int j = i; j < std::min(w.cut, std::min(i + 70, HZ2 - 20)); ++j)
                if (boolAt(k[0], j, w) && !holds(k[1], i, Word{j, 2})) return false;
            if (w.cut != INF && w.kind == 1 && w.cut >= i) {
                // b holds at the TOP letters: cut there with BOTTOM is not
                // representable together with the TOP run; refuse loudly.
                throw std::runtime_error("reject_on over a TOP suffix not supported");
            }
            return true;
        }
        throw std::runtime_error("holds " + o);
    }
};

static std::vector<Trace> readTraces(const std::string& path, int L) {
    std::ifstream in(path);
    std::vector<Trace> out;
    std::string a, b, c, d, r, x;
    while (in >> a >> b >> c >> d >> r >> x) {
        Trace t;
        t.A = std::stoul(a, nullptr, 16); t.B = std::stoul(b, nullptr, 16); t.C = std::stoul(c, nullptr, 16);
        t.D = std::stoul(d, nullptr, 16); t.R = std::stoul(r, nullptr, 16); t.X = std::stoull(x, nullptr, 16);
        t.L = L;
        out.push_back(t);
    }
    return out;
}

// ---------------- random generation ----------------
struct Gen {
    std::mt19937 rng;
    explicit Gen(unsigned s) : rng(s) {}
    int pick(int n) { return std::uniform_int_distribution<int>(0, n - 1)(rng); }
    std::string atom() { const char* a[] = {"a", "b", "c", "d"}; return a[pick(4)]; }
    std::string boolean(int depth) {
        int c = pick(depth > 0 ? 10 : 6);
        switch (c) {
        case 0: case 1: case 2: case 3: return atom();
        case 4: return "(! " + atom() + ")";
        case 5: { const char* f[] = {"rose", "fell", "stable", "changed"}; return pick(3) == 0 ? "(" + std::string(f[pick(4)]) + " " + atom() + ")" : atom(); }
        case 6: return "(&& " + boolean(depth - 1) + " " + boolean(depth - 1) + ")";
        case 7: return "(|| " + boolean(depth - 1) + " " + boolean(depth - 1) + ")";
        case 8: return "(past " + std::to_string(1 + pick(2)) + " " + atom() + ")";
        default: return "(x< " + std::to_string(1 + pick(6)) + ")";
        }
    }
    std::string rng2(bool allowInf, int lo = 0) {
        int m = lo + pick(3), n = m + pick(3);
        if (allowInf && pick(5) == 0) return std::to_string(m) + " $";
        return std::to_string(m) + " " + std::to_string(n);
    }
    // non-empty sequences only
    std::string seq(int depth) {
        if (depth <= 0) return boolean(1);
        int c = pick(14);
        switch (c) {
        case 0: case 1: return boolean(1);
        case 2: return "(cat " + std::to_string(1 + pick(2)) + " " + seq(depth - 1) + " " + seq(depth - 1) + ")";
        case 3: return "(catr " + rng2(true, 1) + " " + seq(depth - 1) + " " + seq(depth - 1) + ")";
        case 4: return "(## " + std::to_string(pick(3)) + " " + seq(depth - 1) + ")";
        case 5: return "(* " + rng2(true, 1) + " " + seq(depth - 1) + ")";
        case 6: return "(-> " + rng2(false, 1) + " " + boolean(1) + ")";
        case 7: return "(= " + rng2(false, 1) + " " + boolean(1) + ")";
        case 8: return "(thr " + boolean(1) + " " + seq(depth - 1) + ")";
        case 9: return "(within " + seq(depth - 1) + " " + seq(depth - 1) + ")";
        case 10: return "(intersect " + seq(depth - 1) + " " + seq(depth - 1) + ")";
        case 11: return "(sand " + seq(depth - 1) + " " + seq(depth - 1) + ")";
        case 12: return "(sor " + seq(depth - 1) + " " + seq(depth - 1) + ")";
        default: return "(fm " + seq(depth - 1) + ")";
        }
    }
    // safety-leaning properties; no strong eventualities by default
    std::string prop(int depth, bool liveOK) {
        if (depth <= 0) return pick(2) ? boolean(1) : seq(1);
        int c = pick(liveOK ? 20 : 17);
        switch (c) {
        case 0: case 1: case 2: return "(|-> " + seq(depth - 1) + " " + prop(depth - 1, liveOK) + ")";
        case 3: case 4: return "(|=> " + seq(depth - 1) + " " + prop(depth - 1, liveOK) + ")";
        case 5: return seq(depth);
        case 6: return "(not " + seq(depth - 1) + ")";
        case 7: return "(and " + prop(depth - 1, liveOK) + " " + prop(depth - 1, liveOK) + ")";
        case 8: return "(or " + prop(depth - 1, liveOK) + " " + prop(depth - 1, liveOK) + ")";
        case 9: return "(ifelse " + boolean(1) + " " + prop(depth - 1, liveOK) + " " + prop(depth - 1, liveOK) + ")";
        case 10: return "(nexttimen " + std::to_string(pick(3)) + " " + prop(depth - 1, liveOK) + ")";
        case 11: return "(alwaysr " + rng2(false) + " " + prop(depth - 1, liveOK) + ")";
        case 12: return "(eventuallyr " + rng2(false) + " " + prop(depth - 1, liveOK) + ")";
        case 13: return "(until " + boolean(1) + " " + boolean(1) + ")";
        case 14: return "(until_with " + boolean(1) + " " + boolean(1) + ")";
        case 15: return "(#-# " + seq(depth - 1) + " " + prop(depth - 1, liveOK) + ")";
        case 16: return "(implies " + prop(depth - 1, liveOK) + " " + prop(depth - 1, liveOK) + ")";
        case 17: return "(s_until " + boolean(1) + " " + boolean(1) + ")";
        case 18: return "(s_eventually " + boolean(1) + ")";
        default: return "(strong " + seq(depth - 1) + ")";
        }
    }
};

int main(int argc, char** argv) {
    try {
        std::string mode = argc > 1 ? argv[1] : "";
        if (mode == "gen") {
            Gen g(std::stoul(argv[2]));
            int depth = std::stoi(argv[3]);
            bool live = argc > 4 && std::string(argv[4]) == "live";
            std::cout << g.prop(depth, live) << "\n";
            return 0;
        }
        Lexer lx; lx.s = argv[2];
        NP root = parse(lx);
        if (mode == "print") { std::cout << pr(root) << "\n"; return 0; }
        if (mode != "eval") return 2;
        int L = std::stoi(argv[4]);
        auto traces = readTraces(argv[3], L);
        // top-level disable iff is evaluated operationally for timing
        NP body = root, abort;
        if (root->op == "disable") { abort = root->kids[0]; body = root->kids[1]; }
        for (size_t t = 0; t < traces.size(); ++t) {
            Eval ev(traces[t]);
            Word plain{INF, 0};
            int t0 = -1, det = INF; bool detUnknown = false;
            for (int s = 0; s < HZ - 1; ++s) {
                if (ev.holds(root, s, plain)) continue;
                if (t0 < 0) t0 = s;
                // determination of this attempt
                int d = INF;
                try {
                    for (int j = s; j < s + 70; ++j)
                        if (!ev.holds(body, s, Word{j + 1, 1})) { d = j; break; }
                } catch (const std::exception&) { d = INF; detUnknown = true; }
                det = std::min(det, d);
            }
            std::cout << t << "\t" << (t0 < 0 ? "holds" : "fails") << "\t" << t0 << "\t" << (det == INF || detUnknown ? -1 : det) << "\n";
        }
        return 0;
    } catch (const std::exception& e) {
        std::cerr << "ref: " << e.what() << "\n";
        return 1;
    }
}
