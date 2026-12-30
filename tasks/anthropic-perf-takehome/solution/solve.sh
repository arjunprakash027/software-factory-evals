#!/usr/bin/env bash
set -euo pipefail

cat <<'EOF' > /app/perf_takehome.py
"""Textbook vectorized + scratch-resident + VLIW-scheduled oracle solution."""

from collections import defaultdict
import random
import unittest

from problem import (
    Engine,
    DebugInfo,
    SLOT_LIMITS,
    VLEN,
    N_CORES,
    SCRATCH_SIZE,
    Machine,
    Tree,
    Input,
    HASH_STAGES,
    reference_kernel,
    build_mem_image,
    reference_kernel2,
)

BASELINE = 147734


def _slot_rw(engine: str, slot: tuple) -> tuple[set[int], set[int]]:
    """Return (reads, writes) as sets of scratch addresses for one slot."""
    reads: set[int] = set()
    writes: set[int] = set()
    if engine == "alu":
        _, dst, a1, a2 = slot
        reads.update((a1, a2))
        writes.add(dst)
    elif engine == "valu":
        op = slot[0]
        if op == "vbroadcast":
            _, dst, src = slot
            reads.add(src)
            writes.update(range(dst, dst + VLEN))
        elif op == "multiply_add":
            _, dst, a, b, c = slot
            for base in (a, b, c):
                reads.update(range(base, base + VLEN))
            writes.update(range(dst, dst + VLEN))
        else:
            _, dst, a1, a2 = slot
            reads.update(range(a1, a1 + VLEN))
            reads.update(range(a2, a2 + VLEN))
            writes.update(range(dst, dst + VLEN))
    elif engine == "load":
        op = slot[0]
        if op == "const":
            _, dst, _ = slot
            writes.add(dst)
        elif op == "load":
            _, dst, addr = slot
            reads.add(addr)
            writes.add(dst)
        elif op == "vload":
            _, dst, addr = slot
            reads.add(addr)
            writes.update(range(dst, dst + VLEN))
        elif op == "load_offset":
            _, dst, addr, off = slot
            reads.add(addr + off)
            writes.add(dst + off)
    elif engine == "store":
        op = slot[0]
        if op == "store":
            _, addr, src = slot
            reads.update((addr, src))
        elif op == "vstore":
            _, addr, src = slot
            reads.add(addr)
            reads.update(range(src, src + VLEN))
    elif engine == "flow":
        op = slot[0]
        if op == "select":
            _, dst, cond, a, b = slot
            reads.update((cond, a, b))
            writes.add(dst)
        elif op == "vselect":
            _, dst, cond, a, b = slot
            for base in (cond, a, b):
                reads.update(range(base, base + VLEN))
            writes.update(range(dst, dst + VLEN))
    return reads, writes


class KernelBuilder:
    def __init__(self):
        self.instrs = []
        self.scratch = {}
        self.scratch_debug = {}
        self.scratch_ptr = 0
        self.const_map = {}

    def debug_info(self):
        return DebugInfo(scratch_map=self.scratch_debug)

    def build(self, slots: list[tuple[Engine, tuple]], vliw: bool = True):
        if not vliw:
            return [{engine: [slot]} for engine, slot in slots]
        # Greedy dependency-preserving VLIW list packer.
        bundles: list[dict[str, list[tuple]]] = []
        last_write: dict[int, int] = {}
        last_read: dict[int, int] = {}

        for engine, slot in slots:
            if engine == "debug":
                continue
            reads, writes = _slot_rw(engine, slot)
            earliest = 0
            for r in reads:
                if r in last_write:
                    earliest = max(earliest, last_write[r] + 1)
            for w in writes:
                if w in last_write:
                    earliest = max(earliest, last_write[w] + 1)
                if w in last_read:
                    earliest = max(earliest, last_read[w])
            cycle = earliest
            while True:
                if cycle == len(bundles):
                    bundles.append({})
                bucket = bundles[cycle]
                cur = bucket.get(engine, [])
                if len(cur) < SLOT_LIMITS[engine]:
                    bucket.setdefault(engine, []).append(slot)
                    break
                cycle += 1
            for r in reads:
                if cycle > last_read.get(r, -1):
                    last_read[r] = cycle
            for w in writes:
                if cycle > last_write.get(w, -1):
                    last_write[w] = cycle
        return bundles

    def add(self, engine, slot):
        self.instrs.append({engine: [slot]})

    def alloc_scratch(self, name=None, length=1):
        addr = self.scratch_ptr
        if name is not None:
            self.scratch[name] = addr
            self.scratch_debug[addr] = (name, length)
        self.scratch_ptr += length
        assert self.scratch_ptr <= SCRATCH_SIZE, "Out of scratch space"
        return addr

    def build_kernel(
        self, forest_height: int, n_nodes: int, batch_size: int, rounds: int
    ):
        assert batch_size % VLEN == 0
        n_vecs = batch_size // VLEN
        use_one_based_indices = n_nodes == (2 ** (forest_height + 1) - 1)

        tmp = self.alloc_scratch("tmp")
        forest_values_p = self.alloc_scratch("forest_values_p")
        inp_indices_p = self.alloc_scratch("inp_indices_p")
        inp_values_p = self.alloc_scratch("inp_values_p")

        slots: list[tuple[str, tuple]] = []

        # Load header pointers (mem[4], mem[5], mem[6]).
        c4 = self.alloc_scratch("c4")
        c5 = self.alloc_scratch("c5")
        c6 = self.alloc_scratch("c6")
        slots.append(("load", ("const", c4, 4)))
        slots.append(("load", ("const", c5, 5)))
        slots.append(("load", ("const", c6, 6)))
        slots.append(("load", ("load", forest_values_p, c4)))
        slots.append(("load", ("load", inp_indices_p, c5)))
        slots.append(("load", ("load", inp_values_p, c6)))

        # Scalar & vector constants.
        one_s = self.alloc_scratch("one_s")
        two_s = self.alloc_scratch("two_s")
        n_nodes_s = self.alloc_scratch("n_nodes_s")
        v_one = self.alloc_scratch("v_one", VLEN)
        v_two = self.alloc_scratch("v_two", VLEN)
        v_nnodes = self.alloc_scratch("v_nnodes", VLEN)
        slots.append(("load", ("const", one_s, 1)))
        slots.append(("load", ("const", two_s, 2)))
        slots.append(("load", ("const", n_nodes_s, n_nodes)))
        slots.append(("valu", ("vbroadcast", v_one, one_s)))
        slots.append(("valu", ("vbroadcast", v_two, two_s)))
        slots.append(("valu", ("vbroadcast", v_nnodes, n_nodes_s)))
        if use_one_based_indices:
            forest_base_s = self.alloc_scratch("forest_base_s")
            slots.append(("alu", ("-", forest_base_s, forest_values_p, one_s)))

        # The walk starts at node zero and revisits depths 0, 1, and 2 after
        # every wrap. Cache those contiguous tree values for vector selection.
        cached_node_vectors = None
        if n_nodes >= 7:
            cached_nodes = self.alloc_scratch("cached_nodes", VLEN)
            slots.append(("load", ("vload", cached_nodes, forest_values_p)))
            cached_node_vectors = []
            for node_idx in range(7):
                node_vector = self.alloc_scratch(f"cached_node_{node_idx}", VLEN)
                slots.append(("valu", ("vbroadcast", node_vector, cached_nodes + node_idx)))
                cached_node_vectors.append(node_vector)
            if use_one_based_indices:
                six_s = self.alloc_scratch("six_s")
                v_six = self.alloc_scratch("v_six", VLEN)
                slots.append(("load", ("const", six_s, 6)))
                slots.append(("valu", ("vbroadcast", v_six, six_s)))
            else:
                five_s = self.alloc_scratch("five_s")
                v_five = self.alloc_scratch("v_five", VLEN)
                slots.append(("load", ("const", five_s, 5)))
                slots.append(("valu", ("vbroadcast", v_five, five_s)))

        v_hash_c1 = []
        v_hash_c3 = []
        for hi, (op1, val1, op2, op3, val3) in enumerate(HASH_STAGES):
            cs1 = self.alloc_scratch(f"h{hi}_c1_s")
            cs3 = self.alloc_scratch(f"h{hi}_c3_s")
            cv1 = self.alloc_scratch(f"h{hi}_c1_v", VLEN)
            cv3 = self.alloc_scratch(f"h{hi}_c3_v", VLEN)
            slots.append(("load", ("const", cs1, val1)))
            if op1 == "+" and op2 == "+" and op3 == "<<":
                val3 = (1 + (1 << val3)) % (2**32)
            slots.append(("load", ("const", cs3, val3)))
            slots.append(("valu", ("vbroadcast", cv1, cs1)))
            slots.append(("valu", ("vbroadcast", cv3, cs3)))
            v_hash_c1.append(cv1)
            v_hash_c3.append(cv3)

        # Keep all indices and values resident in scratch.
        idx_buf = self.alloc_scratch("idx_buf", batch_size)
        val_buf = self.alloc_scratch("val_buf", batch_size)
        base_ptrs = []
        for vi in range(n_vecs):
            off_s = self.alloc_scratch(f"off_{vi}")
            ip = self.alloc_scratch(f"ip_{vi}")
            vp = self.alloc_scratch(f"vp_{vi}")
            slots.append(("load", ("const", off_s, vi * VLEN)))
            slots.append(("alu", ("+", ip, inp_indices_p, off_s)))
            slots.append(("alu", ("+", vp, inp_values_p, off_s)))
            slots.append(("load", ("vload", idx_buf + vi * VLEN, ip)))
            slots.append(("load", ("vload", val_buf + vi * VLEN, vp)))
            if use_one_based_indices:
                slots.append(("valu", ("+", idx_buf + vi * VLEN, idx_buf + vi * VLEN, v_one)))
            base_ptrs.append((ip, vp))

        # Use separate workspaces for all 32 vector streams to expose instruction-level parallelism.
        tiles = 32
        shallow_tiles = 8
        t_node = [self.alloc_scratch(f"t_node_{t}", VLEN) for t in range(shallow_tiles)]
        t_addr = [self.alloc_scratch(f"t_addr_{t}", VLEN) for t in range(shallow_tiles)]
        t_tmp1 = [self.alloc_scratch(f"t_tmp1_{t}", VLEN) for t in range(tiles)]
        t_tmp2 = [self.alloc_scratch(f"t_tmp2_{t}", VLEN) for t in range(tiles)]

        visits = [(r, v) for r in range(rounds) for v in range(n_vecs)]
        visits.sort(key=lambda p: (p[0] * 2 + p[1], p[1]))
        for _r, vi in visits:
            t = vi % tiles
            iv = idx_buf + vi * VLEN
            vv = val_buf + vi * VLEN
            nv = t_node[t % shallow_tiles]
            av = t_addr[t % shallow_tiles]
            x1 = t_tmp1[t]
            x2 = t_tmp2[t]

            # Use cached values while indices are in the first 3 levels.
            phase = _r % (forest_height + 1)
            if cached_node_vectors is not None and phase < 3:
                if phase == 0:
                    node_value = cached_node_vectors[0]
                elif phase == 1:
                    compare_value = v_two if use_one_based_indices else v_one
                    slots.append(("valu", ("==", x1, iv, compare_value)))
                    slots.append(("flow", ("vselect", nv, x1, cached_node_vectors[1], cached_node_vectors[2])))
                    node_value = nv
                else:
                    slots.append(("valu", ("&", x1, iv, v_one)))
                    if use_one_based_indices:
                        slots.append(("valu", ("<", x2, iv, v_six)))
                        slots.append(("flow", ("vselect", nv, x1, cached_node_vectors[4], cached_node_vectors[3])))
                        slots.append(("flow", ("vselect", av, x1, cached_node_vectors[6], cached_node_vectors[5])))
                    else:
                        slots.append(("valu", ("<", x2, iv, v_five)))
                        slots.append(("flow", ("vselect", nv, x1, cached_node_vectors[3], cached_node_vectors[4])))
                        slots.append(("flow", ("vselect", av, x1, cached_node_vectors[5], cached_node_vectors[6])))
                    slots.append(("flow", ("vselect", nv, x2, nv, av)))
                    node_value = nv
                slots.append(("valu", ("^", vv, vv, node_value)))
            else:
                # Gather tree values for 8 lanes.
                scalar_base = forest_base_s if use_one_based_indices else forest_values_p
                for lane in range(VLEN):
                    slots.append(("alu", ("+", x2 + lane, scalar_base, iv + lane)))
                for lane in range(VLEN):
                    slots.append(("load", ("load_offset", x1, x2, lane)))
                slots.append(("valu", ("^", vv, vv, x1)))

            # val = myhash(val ^ node_val)
            for hi, (op1, _, op2, op3, _) in enumerate(HASH_STAGES):
                if op1 == "+" and op2 == "+" and op3 == "<<":
                    # a + c + (a << k) == a * (1 + 2**k) + c mod 2**32.
                    slots.append(("valu", ("multiply_add", vv, vv, v_hash_c3[hi], v_hash_c1[hi])))
                else:
                    if vi % 4 < 2:
                        for lane in range(VLEN):
                            slots.append(("alu", (op1, x1 + lane, vv + lane, v_hash_c1[hi] + lane)))
                    else:
                        slots.append(("valu", (op1, x1, vv, v_hash_c1[hi])))
                    slots.append(("valu", (op3, x2, vv, v_hash_c3[hi])))
                    slots.append(("valu", (op2, vv, x1, x2)))

            # One-based indices use j' = 2*j + (val & 1).
            for lane in range(VLEN):
                slots.append(("alu", ("&", x1 + lane, vv + lane, v_one + lane)))
            if use_one_based_indices:
                if phase == forest_height:
                    slots.append(("valu", ("vbroadcast", iv, one_s)))
                else:
                    slots.append(("valu", ("multiply_add", iv, iv, v_two, x1)))
            else:
                # idx' = 2*idx + 1 + (val & 1), then wrap at n_nodes.
                slots.append(("valu", ("+", x1, x1, v_one)))
                slots.append(("valu", ("multiply_add", iv, iv, v_two, x1)))
                slots.append(("valu", ("<", x2, iv, v_nnodes)))
                slots.append(("valu", ("*", iv, iv, x2)))

        # Write back final values (and indices for completeness).
        for vi in range(n_vecs):
            ip, vp = base_ptrs[vi]
            if use_one_based_indices:
                idx_vector = idx_buf + vi * VLEN
                slots.append(("valu", ("-", idx_vector, idx_vector, v_one)))
            slots.append(("store", ("vstore", vp, val_buf + vi * VLEN)))
            slots.append(("store", ("vstore", ip, idx_buf + vi * VLEN)))

        self.instrs = self.build(slots, vliw=True)


def do_kernel_test(
    forest_height: int,
    rounds: int,
    batch_size: int,
    seed: int = 123,
    trace: bool = False,
    prints: bool = False,
):
    print(f"{forest_height=}, {rounds=}, {batch_size=}")
    random.seed(seed)
    forest = Tree.generate(forest_height)
    inp = Input.generate(forest, batch_size, rounds)
    mem = build_mem_image(forest, inp)

    kb = KernelBuilder()
    kb.build_kernel(forest.height, len(forest.values), len(inp.indices), rounds)

    machine = Machine(
        mem,
        kb.instrs,
        kb.debug_info(),
        n_cores=N_CORES,
        trace=trace,
    )
    machine.enable_pause = False
    machine.enable_debug = False
    machine.prints = prints
    machine.run()
    for ref_mem in reference_kernel2(mem):
        pass
    inp_values_p = ref_mem[6]
    assert (
        machine.mem[inp_values_p : inp_values_p + len(inp.values)]
        == ref_mem[inp_values_p : inp_values_p + len(inp.values)]
    )
    print("CYCLES: ", machine.cycle)
    print("Speedup over baseline: ", BASELINE / machine.cycle)
    return machine.cycle


class Tests(unittest.TestCase):
    def test_ref_kernels(self):
        """
        Test the reference kernels against each other
        """
        random.seed(123)
        for i in range(10):
            f = Tree.generate(4)
            inp = Input.generate(f, 10, 6)
            mem = build_mem_image(f, inp)
            reference_kernel(f, inp)
            for _ in reference_kernel2(mem, {}):
                pass
            assert inp.indices == mem[mem[5] : mem[5] + len(inp.indices)]
            assert inp.values == mem[mem[6] : mem[6] + len(inp.values)]

    def test_kernel_trace(self):
        # Full-scale example for performance testing
        do_kernel_test(10, 16, 256, trace=True, prints=False)

    def test_kernel_cycles(self):
        do_kernel_test(10, 16, 256)


if __name__ == "__main__":
    unittest.main()
EOF
