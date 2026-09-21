from __future__ import annotations

from langgraph.graph import END, START

from app.core.agent.graph import AGENT_GRAPH, build_agent_graph
from app.core.agent.graph_state import NODE_AGENT_LOOP, NODE_HYDRATE, NODE_PERSIST, NODE_PREFLIGHT, NODE_VERIFY

START_NODE = "__start__"
END_NODE = "__end__"


def _edges() -> list[tuple[str, str]]:
    return [(e.source, e.target) for e in AGENT_GRAPH.get_graph().edges]


def _successors(node: str) -> set[str]:
    return {t for s, t in _edges() if s == node}


def _paths_to_end(start: str = START_NODE) -> list[list[str]]:
    paths: list[list[str]] = []

    def walk(node: str, seen: list[str]) -> None:
        if node == END_NODE:
            paths.append(seen)
            return
        for target in sorted(_successors(node)):
            if target in seen:
                continue
            walk(target, seen + [target])

    walk(start, [start])
    return paths


class TestNodesAreReal:
    def test_every_node_has_a_callable_that_is_not_an_identity_function(self):
        import inspect

        builder = build_agent_graph()
        for name, node in builder.nodes.items():
            fn = getattr(node, "runnable", None) or node
            # LangGraph wraps the node in a RunnableCallable; async nodes land on afunc, sync ones on func.
            target = getattr(fn, "afunc", None) or getattr(fn, "func", None) or fn
            assert callable(target), f"node {name!r} has no callable"

            source = ""
            try:
                source = inspect.getsource(target)
            except (OSError, TypeError):
                pass
            if source:
                stripped = source.replace(" ", "").replace("\n", "")
                assert "lambdastate:state" not in stripped, (
                    f"node {name!r} is an identity function — this is the exact "
                    f"defect the previous graph shipped with"
                )

    def test_every_declared_node_is_reachable_from_start(self):
        reachable = {n for path in _paths_to_end() for n in path}
        declared = {NODE_PREFLIGHT, NODE_HYDRATE, NODE_AGENT_LOOP, NODE_VERIFY, NODE_PERSIST}
        assert declared <= reachable, f"unreachable nodes: {declared - reachable}"


class TestTopology:
    def test_start_enters_at_preflight(self):
        assert _successors(START_NODE) == {NODE_PREFLIGHT}

    def test_preflight_can_skip_the_agent(self):
        assert _successors(NODE_PREFLIGHT) == {NODE_HYDRATE, NODE_PERSIST}

    def test_the_agent_runs_after_hydration(self):
        assert _successors(NODE_HYDRATE) == {NODE_AGENT_LOOP}

    def test_persist_is_the_only_exit(self):
        for path in _paths_to_end():
            assert path[-2] == NODE_PERSIST, f"path exits without persisting: {path}"


class TestVerificationCannotBeBypassed:
    def test_no_path_reaches_the_customer_from_the_agent_without_verifying(self):
        offenders = [
            path for path in _paths_to_end()
            if NODE_AGENT_LOOP in path and NODE_VERIFY not in path
        ]
        assert not offenders, (
            "a path runs the agent and reaches the customer without verification: "
            f"{offenders}"
        )

    def test_verify_sits_between_the_agent_and_persistence(self):
        for path in _paths_to_end():
            if NODE_AGENT_LOOP not in path:
                continue
            assert path.index(NODE_AGENT_LOOP) < path.index(NODE_VERIFY) < path.index(NODE_PERSIST), (
                f"verification is out of order on path: {path}"
            )

    def test_the_agent_has_exactly_one_successor(self):
        assert _successors(NODE_AGENT_LOOP) == {NODE_VERIFY}


class TestCheckpointerIsOffTheAnswerPath:
    def test_the_compiled_answer_graph_has_no_checkpointer(self):
        """A checkpointer adds 5-15 Postgres round trips per turn; only approval graphs attach one."""
        checkpointer = getattr(AGENT_GRAPH, "checkpointer", None)
        assert not checkpointer, (
            "the answer path compiled with a checkpointer — see decision 25"
        )


class TestQuotaMessageDoesNotLeakMerchantBilling:
    def test_the_message_names_no_plan_limit_or_billing_state(self):
        from app.core.agent.graph_preflight import QUOTA_BLOCKED_MESSAGE

        lowered = QUOTA_BLOCKED_MESSAGE.lower()
        leaks = [
            word for word in
            ("upgrade", "plan", "quota", "limit", "billing", "subscription",
             "credits", "usage", "invoice", "payment")
            if word in lowered
        ]
        assert not leaks, (
            f"the customer-facing quota message discloses merchant billing "
            f"state: {leaks}"
        )

    def test_the_message_gives_the_customer_a_way_forward(self):
        from app.core.agent.graph_preflight import QUOTA_BLOCKED_MESSAGE

        assert "store" in QUOTA_BLOCKED_MESSAGE.lower()


class TestWhatTheVerifyNodeCarriesOut:
    def _carried(self) -> set[str]:
        import ast
        import inspect

        from app.core.agent import graph

        tree = ast.parse(inspect.getsource(graph.verify))
        return {
            node.value
            for node in ast.walk(tree)
            if isinstance(node, ast.Constant) and isinstance(node.value, str)
        }

    def test_the_gates_verdict_leaves_the_node(self):
        assert "faithfulness_verdict" in self._carried(), (
            "the groundedness verdict is computed inside this node and dropped "
            "on the way out, so everything downstream reports UNCHECKED"
        )

    def test_the_decisions_a_customer_sees_all_leave_the_node(self):
        carried = self._carried()
        for key in ("answer", "citations", "response_type", "confidence", "verification_passed"):
            assert key in carried, f"{key} is decided in verify and never leaves it"

    def test_the_verdict_is_a_declared_state_key(self):
        from app.core.agent.graph_state import AgentState

        assert "faithfulness_verdict" in AgentState.__annotations__
