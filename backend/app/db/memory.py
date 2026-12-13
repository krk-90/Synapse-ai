"""Basic Supabase-backed memory system for user interests and past discoveries."""

from app.db.supabase_client import SupabaseRepository
from app.schemas import DiscoveredResult, InterestNode, MemoryContext


class MemoryService:
    """Retrieves relevant prior context before investigations and persists useful outcomes."""

    def __init__(self, repo: SupabaseRepository) -> None:
        self.repo = repo

    def load_context(self, current_interests: list[str]) -> MemoryContext:
        rows = (
            self.repo.client.table("memory")
            .select("memory_type,memory_key,content,relevance_weight")
            .eq("user_id", self.repo.user_id)
            .order("updated_at", desc=True)
            .limit(40)
            .execute()
        ).data or []

        prior_interests: list[str] = []
        recent_objectives: list[str] = []
        known_entities: list[dict] = []
        past_results_count = 0

        current_lower = {i.lower() for i in current_interests}
        for row in rows:
            mtype = row.get("memory_type")
            content = row.get("content") or {}
            if mtype == "interest":
                topic = content.get("topic") or row.get("memory_key")
                if topic and topic.lower() not in current_lower and topic not in prior_interests:
                    prior_interests.append(topic)
            elif mtype == "investigation_context":
                obj = content.get("objective")
                if obj and obj not in recent_objectives:
                    recent_objectives.append(obj)
            elif mtype == "discovered_entity":
                if len(known_entities) < 10:
                    known_entities.append(content)
            elif mtype == "past_result":
                past_results_count += int(content.get("result_count", 1))

        return MemoryContext(
            prior_interests=prior_interests[:10],
            recent_objectives=recent_objectives[:5],
            known_entities=known_entities,
            past_results_count=past_results_count,
        )

    def persist_investigation_memory(
        self,
        investigation_id: str,
        objective: str,
        interest_nodes: list[InterestNode],
        results: list[DiscoveredResult],
    ) -> None:
        records: list[dict] = [
            {
                "user_id": self.repo.user_id,
                "memory_type": "investigation_context",
                "memory_key": f"inv:{investigation_id}",
                "content": {
                    "objective": objective,
                    "topics": [n.topic for n in interest_nodes],
                },
                "source_investigation_id": investigation_id,
                "relevance_weight": 1.0,
            },
            {
                "user_id": self.repo.user_id,
                "memory_type": "past_result",
                "memory_key": f"summary:{investigation_id}",
                "content": {
                    "objective": objective,
                    "result_count": len(results),
                    "platforms": sorted({r.platform for r in results}),
                },
                "source_investigation_id": investigation_id,
                "relevance_weight": 0.9,
            },
        ]

        for node in interest_nodes[:12]:
            records.append(
                {
                    "user_id": self.repo.user_id,
                    "memory_type": "interest",
                    "memory_key": node.topic.lower(),
                    "content": {
                        "topic": node.topic,
                        "category": node.category,
                        "origin": node.origin,
                    },
                    "source_investigation_id": investigation_id,
                    "relevance_weight": round(float(node.confidence), 3),
                }
            )

        for entity in results[:10]:
            records.append(
                {
                    "user_id": self.repo.user_id,
                    "memory_type": "discovered_entity",
                    "memory_key": f"{entity.platform}:{entity.profile_url}",
                    "content": {
                        "name": entity.name,
                        "entity_type": entity.entity_type,
                        "platform": entity.platform,
                        "profile_url": entity.profile_url,
                        "matched_interests": entity.matched_interests,
                    },
                    "source_investigation_id": investigation_id,
                    "relevance_weight": round(float(entity.relevance_score), 3),
                }
            )

        self.repo.client.table("memory").upsert(
            records, on_conflict="user_id,memory_type,memory_key"
        ).execute()
