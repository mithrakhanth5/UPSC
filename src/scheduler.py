import os
from datetime import date
from typing import Dict, Any
from config.settings import STATE_FILE_PATH, SYLLABUS_FILE_PATH, TOTAL_PLAN_DAYS
from src.utils import load_json, save_json, get_ist_now

START_DATE_IST = date(2026, 12, 3)


class CycleScheduler:
    """Manages the 300-Day UPSC Plan: 100 cycles x (2 Days Deep Learning + Skill Lab + 1 Day Practice & Test)."""

    def __init__(self, use_calendar: bool = False):
        self.syllabus_data = load_json(SYLLABUS_FILE_PATH, default={"modules": []})
        self.modules = self.syllabus_data.get("modules", [])
        self.total_days = int(self.syllabus_data.get("total_days", TOTAL_PLAN_DAYS))
        self.state = load_json(STATE_FILE_PATH, default={
            "current_topic_index": 0,
            "cycle_day": 1,
            "streak_days": 0,
            "total_study_days": 0,
            "total_tests_conducted": 0,
            "last_run_date": None,
            "current_cycle_topics": [],
            "completed_topic_ids": [],
            "test_scores": [],
            "current_test": None
        })
        if use_calendar or os.getenv("VERCEL") == "1" or os.getenv("USE_CALENDAR_SCHEDULE", "").lower() == "true":
            self.sync_from_ist_calendar()

    def sync_from_ist_calendar(self) -> None:
        """Deterministically computes 300-day plan progress from START_DATE_IST."""
        num_modules = len(self.modules)
        if num_modules == 0:
            return
        today_ist = get_ist_now().date()
        days_elapsed = max(0, (today_ist - START_DATE_IST).days)
        cycle_number = days_elapsed // 3
        cycle_day = (days_elapsed % 3) + 1
        idx = (cycle_number * 2) % num_modules
        completed_count = min(cycle_number * 2, num_modules)
        self.state["current_topic_index"] = idx
        self.state["cycle_day"] = cycle_day
        self.state["streak_days"] = days_elapsed + 1
        self.state["total_study_days"] = days_elapsed + 1
        self.state["total_tests_conducted"] = cycle_number
        self.state["completed_topic_ids"] = [self.modules[i]["id"] for i in range(completed_count)]

    def get_day_number(self) -> int:
        study_days = int(self.state.get("total_study_days", 0) or 0)
        if study_days > 0:
            return ((study_days - 1) % self.total_days) + 1
        idx = int(self.state.get("current_topic_index", 0) or 0)
        cycle_day = int(self.state.get("cycle_day", 1) or 1)
        return ((idx // 2) * 3 + cycle_day - 1) % self.total_days + 1

    def get_current_plan(self) -> Dict[str, Any]:
        """Determines today's topic, phase, and skill lab based on the 3-day cycle."""
        num_modules = len(self.modules)
        if num_modules == 0:
            raise ValueError("No modules found in syllabus JSON!")

        idx = self.state.get("current_topic_index", 0) % num_modules
        cycle_day = self.state.get("cycle_day", 1)
        day_num = self.get_day_number()
        cycle_num = ((day_num - 1) // 3) + 1

        if cycle_day == 1:
            topic_a = self.modules[idx]
            return {
                "phase": "LEARN_1",
                "program_phase": topic_a.get("phase", "300-Day UPSC Mastery"),
                "phase_title": f"Day {day_num}/{self.total_days} • Deep Learning (Topic 1 of 2)",
                "cycle_day": 1,
                "day_number": day_num,
                "total_days": self.total_days,
                "cycle_number": cycle_num,
                "primary_topic": topic_a,
                "paired_topic": None,
                "is_test_day": False,
                "description": (
                    f"Day {day_num} of {self.total_days} (Cycle {cycle_num}/100): "
                    f"Master '{topic_a['topic']}' + Skill: {topic_a.get('skill_focus', 'Active Recall')}."
                ),
            }
        elif cycle_day == 2:
            next_idx = (idx + 1) % num_modules
            topic_b = self.modules[next_idx]
            return {
                "phase": "LEARN_2",
                "program_phase": topic_b.get("phase", "300-Day UPSC Mastery"),
                "phase_title": f"Day {day_num}/{self.total_days} • Deep Learning (Topic 2 of 2)",
                "cycle_day": 2,
                "day_number": day_num,
                "total_days": self.total_days,
                "cycle_number": cycle_num,
                "primary_topic": topic_b,
                "paired_topic": self.modules[idx],
                "is_test_day": False,
                "description": (
                    f"Day {day_num} of {self.total_days} (Cycle {cycle_num}/100): "
                    f"Master '{topic_b['topic']}' + Skill: {topic_b.get('skill_focus', 'Analytical Framing')}. "
                    "Tomorrow is Practice & Test Day!"
                ),
            }
        else:
            next_idx = (idx + 1) % num_modules
            topic_a = self.modules[idx]
            topic_b = self.modules[next_idx]
            return {
                "phase": "PRACTICE_TEST",
                "program_phase": topic_a.get("phase", "300-Day UPSC Mastery"),
                "phase_title": f"Day {day_num}/{self.total_days} • UPSC Practice, Skill Drill & Mock Test",
                "cycle_day": 3,
                "day_number": day_num,
                "total_days": self.total_days,
                "cycle_number": cycle_num,
                "primary_topic": topic_a,
                "paired_topic": topic_b,
                "is_test_day": True,
                "description": (
                    f"Day {day_num} Test Day! Evaluating '{topic_a['topic']}' and '{topic_b['topic']}' "
                    "across Prelims MCQs, Mains writing, and practical UPSC skills."
                ),
            }

    def advance_cycle(self, email_sent: bool = True) -> None:
        """Advances local state to the next day after today's mission is dispatched."""
        cycle_day = self.state.get("cycle_day", 1)
        idx = self.state.get("current_topic_index", 0)
        num_modules = len(self.modules)

        today_str = get_ist_now().strftime("%Y-%m-%d")
        self.state["last_run_date"] = today_str
        if email_sent:
            self.state["last_email_sent_date"] = today_str
        self.state["total_study_days"] = self.state.get("total_study_days", 0) + 1
        self.state["streak_days"] = self.state.get("streak_days", 0) + 1

        if cycle_day == 1:
            topic_a = self.modules[idx % num_modules]
            self.state["cycle_day"] = 2
            self.state["current_cycle_topics"] = [topic_a["id"]]
        elif cycle_day == 2:
            topic_b = self.modules[(idx + 1) % num_modules]
            self.state["cycle_day"] = 3
            current = self.state.get("current_cycle_topics", [])
            if topic_b["id"] not in current:
                current.append(topic_b["id"])
            self.state["current_cycle_topics"] = current
        else:
            topic_a = self.modules[idx % num_modules]
            topic_b = self.modules[(idx + 1) % num_modules]
            completed = self.state.get("completed_topic_ids", [])
            for t in [topic_a["id"], topic_b["id"]]:
                if t not in completed:
                    completed.append(t)
            self.state["completed_topic_ids"] = completed

            self.state["total_tests_conducted"] = self.state.get("total_tests_conducted", 0) + 1
            self.state["cycle_day"] = 1
            self.state["current_topic_index"] = (idx + 2) % num_modules
            self.state["current_cycle_topics"] = []

        save_json(STATE_FILE_PATH, self.state)

    def get_progress_summary(self) -> Dict[str, Any]:
        """Calculates 300-day progress metrics for email & Telegram reports."""
        total_topics = len(self.modules)
        completed_count = len(self.state.get("completed_topic_ids", []))
        day_num = self.get_day_number()
        pct = round((day_num / max(self.total_days, 1)) * 100, 1)

        return {
            "day_number": day_num,
            "total_days": self.total_days,
            "cycle_number": ((day_num - 1) // 3) + 1,
            "total_cycles": self.total_days // 3,
            "completed_topics": completed_count,
            "total_topics": total_topics,
            "percentage": pct,
            "streak": self.state.get("streak_days", 0),
            "total_tests": self.state.get("total_tests_conducted", 0),
            "cycle_day": self.state.get("cycle_day", 1),
            "total_study_days": self.state.get("total_study_days", 0),
        }
