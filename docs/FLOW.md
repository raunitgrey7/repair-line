# The graphs

Written by `repair-line diagram`, so they always match the code.

## One phone call

```mermaid
---
config:
  flowchart:
    curve: linear
---
graph TD;
	__start__([<p>__start__</p>]):::first
	save_call(save_call)
	__end__([<p>__end__</p>]):::last
	__start__ --> calling_agent\3a__start__;
	calling_agent\3a__end__ -.-> detail_agent\3a__start__;
	calling_agent\3a__end__ -.-> save_call;
	detail_agent\3a__end__ --> save_call;
	save_call --> __end__;
	subgraph calling_agent
	calling_agent\3a__start__(<p>__start__</p>)
	calling_agent\3adial(dial)
	calling_agent\3amenu(menu)
	calling_agent\3a__end__(<p>__end__</p>)
	calling_agent\3a__start__ --> calling_agent\3adial;
	calling_agent\3adial -.-> calling_agent\3a__end__;
	calling_agent\3adial -.-> calling_agent\3amenu;
	calling_agent\3amenu -.-> calling_agent\3a__end__;
	calling_agent\3adial -.-> calling_agent\3adial;
	calling_agent\3amenu -.-> calling_agent\3amenu;
	end
	subgraph detail_agent
	detail_agent\3a__start__(<p>__start__</p>)
	detail_agent\3aask(ask)
	detail_agent\3aunderstand(understand)
	detail_agent\3aurgent(urgent)
	detail_agent\3awithdraw(withdraw)
	detail_agent\3aanswer_question(answer_question)
	detail_agent\3asettle_slot(settle_slot)
	detail_agent\3afinish(finish)
	detail_agent\3agive_up(give_up)
	detail_agent\3a__end__(<p>__end__</p>)
	detail_agent\3a__start__ --> detail_agent\3aask;
	detail_agent\3aanswer_question --> detail_agent\3asettle_slot;
	detail_agent\3aask --> detail_agent\3aunderstand;
	detail_agent\3asettle_slot -.-> detail_agent\3aask;
	detail_agent\3asettle_slot -.-> detail_agent\3afinish;
	detail_agent\3asettle_slot -.-> detail_agent\3agive_up;
	detail_agent\3aunderstand -.-> detail_agent\3aanswer_question;
	detail_agent\3aunderstand -.-> detail_agent\3agive_up;
	detail_agent\3aunderstand -.-> detail_agent\3asettle_slot;
	detail_agent\3aunderstand -.-> detail_agent\3aurgent;
	detail_agent\3aunderstand -.-> detail_agent\3awithdraw;
	detail_agent\3afinish --> detail_agent\3a__end__;
	detail_agent\3agive_up --> detail_agent\3a__end__;
	detail_agent\3aurgent --> detail_agent\3a__end__;
	detail_agent\3awithdraw --> detail_agent\3a__end__;
	end
	classDef default fill:#f2f0ff,line-height:1.2
	classDef first fill-opacity:0
	classDef last fill:#bfb6fc
```

## The whole evening

```mermaid
---
config:
  flowchart:
    curve: linear
---
graph TD;
	__start__([<p>__start__</p>]):::first
	load_visits(load_visits)
	__end__([<p>__end__</p>]):::last
	__start__ --> load_visits;
	customer_call\3asave_call --> decision_agent\3ajudge_calls;
	load_visits -.-> customer_call\3acalling_agent;
	decision_agent\3apublish --> __end__;
	subgraph customer_call
	customer_call\3acalling_agent(calling_agent)
	customer_call\3adetail_agent(detail_agent)
	customer_call\3asave_call(save_call)
	customer_call\3acalling_agent -.-> customer_call\3adetail_agent;
	customer_call\3acalling_agent -.-> customer_call\3asave_call;
	customer_call\3adetail_agent --> customer_call\3asave_call;
	end
	subgraph decision_agent
	decision_agent\3ajudge_calls(judge_calls)
	decision_agent\3afill_from_waiting_list(fill_from_waiting_list)
	decision_agent\3ahuman_review(human_review)
	decision_agent\3aapply_review(apply_review)
	decision_agent\3apublish(publish)
	decision_agent\3aapply_review --> decision_agent\3afill_from_waiting_list;
	decision_agent\3afill_from_waiting_list -.-> decision_agent\3ahuman_review;
	decision_agent\3afill_from_waiting_list -.-> decision_agent\3apublish;
	decision_agent\3ahuman_review --> decision_agent\3aapply_review;
	decision_agent\3ajudge_calls --> decision_agent\3afill_from_waiting_list;
	end
	classDef default fill:#f2f0ff,line-height:1.2
	classDef first fill-opacity:0
	classDef last fill:#bfb6fc
```
