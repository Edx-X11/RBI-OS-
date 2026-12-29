/* user/sh.c: a small shell that runs in Ring 3. (BSD-2-Clause)
 *
 * It reads a line, and runs the programs on it with fork, execve and wait, the way Unix shells have since the
 * 1970s. Programs are looked for in /bin unless the name has a / in it.
 *
 *   NAME ARGS...            run a program
 *   A | B | C               A's output is B's input, B's is C's (pipes)
 *   A > FILE   A >> FILE    A's output goes to a file (replacing it, or added to the end)
 *   A < FILE                A's input comes from a file
 *   cd [FOLDER]  pwd  exit [CODE]  help
 */
#include "rbi.h"

#define MAX_WORDS 32
#define MAX_STAGES 6

static char line[256];
static char path[64];
static int last_status;

struct stage {
    char *argv[MAX_WORDS];
    int argc;
    char *in, *out;
    int append;
};
static struct stage stages[MAX_STAGES];

static char store[512];          /* the words of the line, each ended by a 0 */

static void clear(struct stage *s) { s->argc = 0; s->in = 0; s->out = 0; s->append = 0; }
static int bad(const char *why) { put(2, why); return -1; }
static int is_mark(char c) { return c == 0 || c == ' ' || c == '\t' || c == '\n' || c == '|' || c == '<' || c == '>'; }

/* Splits the line into stages at | and words at spaces, picking out < FILE, > FILE and >> FILE. Returns the
   number of stages (0 for an empty line), or -1 after saying what's wrong. */
static int parse(const char *p) {
    int n = 0, want_file = 0;
    char *w = store;
    char **target = 0;
    struct stage *s = &stages[0];
    clear(s);
    for (;;) {
        while (*p == ' ' || *p == '\t') p++;
        if (!*p || *p == '\n') break;
        if (*p == '|') {
            p++;
            if (s->argc == 0 || want_file || n + 1 >= MAX_STAGES) return bad("sh: a | needs a program on each side (six at most).\n");
            s->argv[s->argc] = 0;
            s = &stages[++n];
            clear(s);
            continue;
        }
        if (*p == '<' || *p == '>') {
            if (want_file) return bad("sh: a file name is missing after < or >.\n");
            if (*p++ == '<') target = &s->in;
            else {
                s->append = 0;
                if (*p == '>') { p++; s->append = 1; }
                target = &s->out;
            }
            want_file = 1;
            continue;
        }
        char *word = w;
        while (!is_mark(*p)) *w++ = *p++;
        *w++ = 0;
        if (want_file) { *target = word; want_file = 0; }
        else if (s->argc < MAX_WORDS - 1) s->argv[s->argc++] = word;
    }
    if (want_file) return bad("sh: a file name is missing after < or >.\n");
    if (s->argc == 0) return n == 0 ? 0 : bad("sh: a | needs a program on each side (six at most).\n");
    s->argv[s->argc] = 0;
    return n + 1;
}

static void run_stage(struct stage *s) {
    if (s->in) {
        i64 fd = sys(SYS_open, (i64)s->in, O_RDONLY, 0, 0);
        if (fd < 0) { complain("sh", s->in, fd); sys(SYS_exit, 1, 0, 0, 0); }
        sys(SYS_dup2, fd, 0, 0, 0);
        sys(SYS_close, fd, 0, 0, 0);
    }
    if (s->out) {
        i64 fd = sys(SYS_open, (i64)s->out, O_WRONLY | O_CREAT | (s->append ? O_APPEND : O_TRUNC), 0644, 0);
        if (fd < 0) { complain("sh", s->out, fd); sys(SYS_exit, 1, 0, 0, 0); }
        sys(SYS_dup2, fd, 1, 0, 0);
        sys(SYS_close, fd, 0, 0, 0);
    }
    u64 as_usual[4] = { 0, 0, 0, 0 };
    sys(13, 2, (i64)as_usual, 0, 8);       /* Ctrl+C ends the program again, though the shell ignores it */
    const char *name = s->argv[0];
    int has_slash = 0;
    for (const char *c = name; *c; c++) if (*c == '/') has_slash = 1;
    if (has_slash || len(name) > 50) {
        sys(SYS_execve, (i64)name, (i64)s->argv, (i64)environ, 0);
    } else {
        char *d = path;
        for (const char *c = "/bin/"; *c; c++) *d++ = *c;
        for (const char *c = name; *c; c++) *d++ = *c;
        *d = 0;
        sys(SYS_execve, (i64)path, (i64)s->argv, (i64)environ, 0);
    }
    put(2, "sh: "); put(2, name); put(2, ": there's no program with that name. Try help.\n");
    sys(SYS_exit, 127, 0, 0, 0);
}

static void run_pipeline(int n) {
    i64 pids[MAX_STAGES];
    int prev = -1;                         /* the reading end of the pipe from the stage before */
    for (int i = 0; i < n; i++) {
        int p[2] = { -1, -1 };
        if (i + 1 < n && sys(SYS_pipe, (i64)p, 0, 0, 0) < 0) { put(2, "sh: no room for another pipe.\n"); n = i; break; }
        pids[i] = sys(SYS_fork, 0, 0, 0, 0);
        if (pids[i] == 0) {
            if (prev >= 0) { sys(SYS_dup2, prev, 0, 0, 0); sys(SYS_close, prev, 0, 0, 0); }
            if (p[1] >= 0) { sys(SYS_dup2, p[1], 1, 0, 0); sys(SYS_close, p[1], 0, 0, 0); sys(SYS_close, p[0], 0, 0, 0); }
            run_stage(&stages[i]);
        }
        if (pids[i] < 0) put(2, "sh: no room for another task.\n");
        if (prev >= 0) sys(SYS_close, prev, 0, 0, 0);
        if (p[1] >= 0) sys(SYS_close, p[1], 0, 0, 0);
        prev = p[0];
    }
    if (prev >= 0) sys(SYS_close, prev, 0, 0, 0);
    for (int i = 0; i < n; i++) {
        int status = 0;
        if (pids[i] > 0 && sys(SYS_wait4, pids[i], (i64)&status, 0, 0) > 0 && i == n - 1)
            last_status = (status & 0x7f) ? 128 + (status & 0x7f) : status >> 8;
    }
}

static int number(const char *s) { int v = 0; while (*s >= '0' && *s <= '9') v = v * 10 + (*s++ - '0'); return v; }

int main(int argc, char **argv) {
    (void)argc; (void)argv;
    u64 ignore[4] = { 1, 0, 0, 0 };
    sys(13, 2, (i64)ignore, 0, 8);         /* Ctrl+C is for the programs the shell runs, not the shell itself */
    put(1, "RBI shell, running in Ring 3. Type help, or exit to go back.\n");
    for (;;) {
        put(1, "rbi$ ");
        i64 got = sys(SYS_read, 0, (i64)line, sizeof line - 1, 0);
        if (got <= 0) { put(1, "\n"); break; }            /* Ctrl+D */
        line[got] = 0;
        int n = parse(line);
        if (n <= 0) continue;
        struct stage *s = &stages[0];
        if (n == 1 && same(s->argv[0], "exit")) return s->argc > 1 ? number(s->argv[1]) : last_status;
        if (n == 1 && same(s->argv[0], "cd")) {
            i64 r = sys(SYS_chdir, (i64)(s->argc > 1 ? s->argv[1] : "/"), 0, 0, 0);
            if (r < 0) complain("cd", s->argc > 1 ? s->argv[1] : "/", r);
            last_status = r < 0;
            continue;
        }
        if (n == 1 && same(s->argv[0], "pwd")) {
            if (sys(SYS_getcwd, (i64)path, sizeof path, 0, 0) > 0) { put(1, path); put(1, "\n"); }
            continue;
        }
        if (n == 1 && same(s->argv[0], "help")) {
            put(1, "Run a program by its name: ls, cat, wc, echo, env, hello, chello, tasks (they live in /bin).\n"
                   "  A | B        A's output becomes B's input\n"
                   "  A > FILE     A's output goes to FILE (>> adds to the end);  A < FILE reads from it\n"
                   "  cd FOLDER, pwd, exit\n"
                   "Ctrl+C stops the program that is running; Ctrl+D on an empty line leaves the shell.\n");
            continue;
        }
        run_pipeline(n);
    }
    return last_status;
}
