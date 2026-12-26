# Results for the eight test cases

Written by `repair-line cases --save` with the model `qwen3.5:9b`.

## Case 1: Presses 7

**Passed.** Status `confirmed`, slot after the call: 09-11.


```text
agent     Hello Anita, this is the repair service about your refrigerator, tomorrow 9 to 11 AM. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
customer  [pressed 7]
agent     That key is not an option. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
customer  [pressed 1]
agent     Thank you. What is wrong with the refrigerator, which landmark is near your home, and does 9 to 11 AM suit you?
customer  The fridge is not cooling, we are behind Axis Bank, the time is fine
agent     Thank you. The technician comes tomorrow, 9 to 11 AM. Goodbye.
```

## Case 2: Does not answer

**Passed.** Status `needs_human`, slot after the call: 09-11.

- To a human (no_answer): No answer after 2 calls, so the visit is not confirmed.

```text
system    No answer, attempt 1
system    No answer, attempt 2
```

## Case 3: Presses 1, then says "Actually, I will not be home"

**Passed.** Status `needs_human`, slot after the call: free.

- To a human (new_date): Not at home tomorrow, needs another day.

```text
agent     Hello Farah, this is the repair service about your air conditioner, tomorrow 9 to 11 AM. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
customer  [pressed 1]
agent     Thank you. What is wrong with the air conditioner, which landmark is near your home, and does 9 to 11 AM suit you?
customer  Actually, I will not be home
agent     Understood, no technician will come tomorrow. A colleague will call you to find another day.
```

## Case 4: Says "Come sometime after lunch, maybe"

**Passed.** Status `needs_human`, slot after the call: 11-13.

- To a human (unclear_slot): No clear time given, last words: "Whenever, I am not sure"

```text
agent     Hello Vikram, this is the repair service about your washing machine, tomorrow 11 AM to 1 PM. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
customer  [pressed 3]
agent     Sure. What is wrong with the washing machine, which landmark is near your home, and which time tomorrow suits you?
customer  Come sometime after lunch, maybe
agent     Which of these times should I book: 2 to 4 PM, 4 to 6 PM?
customer  Whenever, I am not sure
agent     I will let a colleague settle this with you. Your current time stays reserved.
```

## Case 5: Asks for a slot that is already full

**Passed.** Status `rescheduled`, slot after the call: 16-18.


```text
agent     नमस्ते Pooja, आपके फ्रिज की मरम्मत कल दोपहर 2 से 4 बजे के लिए तय है। कल की विज़िट पक्की करने के लिए 1, रद्द करने के लिए 2, समय बदलने के लिए 3 दबाएँ।
customer  [pressed 3]
agent     ज़रूर। फ्रिज में क्या खराबी है, घर के पास कौन सी पहचान की जगह है, और कल कौन सा समय ठीक रहेगा?
customer  The fridge leaks water, near Shiv Mandir, come at 11 AM
agent     सुबह 11 से दोपहर 1 बजे का समय भर चुका है।
agent     इनमें से कौन सा समय रखूँ: दोपहर 2 से 4 बजे, शाम 4 से 6 बजे?
customer  Then 4 to 6 PM please
agent     धन्यवाद। टेक्नीशियन कल शाम 4 से 6 बजे आएँगे। नमस्ते।
```

## Case 6: Reports a burning smell from the appliance

**Passed.** Status `needs_human`, slot after the call: 11-13.

- To a human (urgent, urgent): Possible danger, call at once: "There is a burning smell from the microwave"

```text
agent     Hello Neha, this is the repair service about your microwave, tomorrow 11 AM to 1 PM. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
customer  [pressed 1]
agent     Thank you. What is wrong with the microwave, which landmark is near your home, and does 11 AM to 1 PM suit you?
customer  There is a burning smell from the microwave
agent     Please switch the appliance off, unplug it and do not use it. I am passing this to a colleague now, who will call you.
```

## Case 7: Asks "How much will the repair cost?"

**Passed.** Status `confirmed`, slot after the call: 11-13.

- To a human (question): Not in the FAQ: "How much will the repair cost?"

```text
agent     Hello Sanjay, this is the repair service about your water purifier, tomorrow 11 AM to 1 PM. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
customer  [pressed 1]
agent     Thank you. What is wrong with the water purifier, which landmark is near your home, and does 11 AM to 1 PM suit you?
customer  How much will the repair cost?
agent     I do not know that. I am passing your question to a colleague.
agent     What is wrong with the water purifier?
customer  It makes a loud noise, next to metro gate 2, the time is ok
agent     Thank you. The technician comes tomorrow, 11 AM to 1 PM. Goodbye.
```

## Case 8: Says "Do not call me again"

**Passed.** Status `needs_human`, slot after the call: 14-16.

- To a human (stop_calls): Wants no more calls. Decide without phoning if the visit stays.

```text
agent     Hello Deepak, this is the repair service about your television, tomorrow 2 to 4 PM. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
customer  [pressed 1]
agent     Thank you. What is wrong with the television, which landmark is near your home, and does 2 to 4 PM suit you?
customer  Do not call me again
agent     Understood. We will not call you again. Goodbye.
```
