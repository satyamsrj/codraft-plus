"""Expanded curated benchmark queries and held-out language modeling passages."""

GENERATIVE_BENCHMARK_QUERIES = [
    {
        "id": "q01_reasoning",
        "category": "Reasoning",
        "query": "If all roses are flowers and some flowers fade quickly, can we conclude that some roses fade quickly? Explain the logical deduction step-by-step.",
        "reference": "No, we cannot conclude that some roses fade quickly. The subset of flowers that fade quickly may not intersect with the subset of flowers that are roses."
    },
    {
        "id": "q02_factual",
        "category": "Factual QA",
        "query": "What causes the apparent retrograde motion of planets in the night sky from an observer on Earth?",
        "reference": "Apparent retrograde motion is an optical illusion caused by the perspective of an observer on Earth overtaking a slower-moving outer planet in its orbit around the Sun."
    },
    {
        "id": "q03_technical",
        "category": "Technical",
        "query": "Explain how optical flow algorithms compute velocity using temporal and spatial image intensity gradients.",
        "reference": "Optical flow uses the brightness constancy constraint: I_x * u + I_y * v + I_t = 0, combining spatial gradients and temporal frame differences to estimate image velocity."
    },
    {
        "id": "q04_reasoning",
        "category": "Reasoning",
        "query": "A bat and a ball cost $1.10 in total. The bat costs $1.00 more than the ball. How much does the ball cost, and why is $0.10 wrong?",
        "reference": "The ball costs $0.05 and the bat costs $1.05. If the ball cost $0.10, the bat would cost $1.10 and the total would be $1.20."
    },
    {
        "id": "q05_technical",
        "category": "Technical",
        "query": "Why does SQLite Write-Ahead Logging (WAL) improve concurrent read and write throughput compared to rollback journals?",
        "reference": "WAL appends changes to a separate log file instead of overwriting the main database pages directly, allowing readers to access a consistent snapshot concurrently with a writer."
    },
    {
        "id": "q06_factual",
        "category": "Factual QA",
        "query": "How does CRISPR-Cas9 target a specific DNA sequence for cleavage?",
        "reference": "CRISPR-Cas9 uses a programmable guide RNA complementary to the target DNA sequence adjacent to a PAM motif to direct the Cas9 endonuclease to make a double-strand break."
    },
    {
        "id": "q07_reasoning",
        "category": "Reasoning",
        "query": "In a race, if you overtake the person in second place, what position are you in now?",
        "reference": "You are in second place, because you took the position of the runner you overtook rather than the runner in first place."
    },
    {
        "id": "q08_technical",
        "category": "Technical",
        "query": "What is the purpose of key-value (KV) caching in autoregressive transformer decoding?",
        "reference": "KV caching stores previously computed key and value tensors across decoding steps so the model only computes attention for the newly generated token instead of reprocessing the full prefix."
    },
    {
        "id": "q09_factual",
        "category": "Factual QA",
        "query": "Why do seasons occur on Earth throughout the year?",
        "reference": "Earth's seasons are caused by the 23.5-degree axial tilt relative to its orbital plane, which changes the angle and duration of sunlight each hemisphere receives."
    },
    {
        "id": "q10_technical",
        "category": "Technical",
        "query": "Explain the difference between precision and recall in binary classification.",
        "reference": "Precision is the fraction of predicted positives that are truly positive, while recall is the fraction of actual positives that the classifier successfully identifies."
    },
    {
        "id": "q11_reasoning",
        "category": "Reasoning",
        "query": "If it takes 5 machines 5 minutes to make 5 widgets, how long would it take 100 machines to make 100 widgets?",
        "reference": "It takes 5 minutes, because each machine produces one widget in 5 minutes independently."
    },
    {
        "id": "q12_factual",
        "category": "Factual QA",
        "query": "What is the role of hemoglobin in human red blood cells?",
        "reference": "Hemoglobin binds oxygen in the lungs via iron-containing heme groups and transports it through the bloodstream to body tissues."
    },
    {
        "id": "q13_technical",
        "category": "Technical",
        "query": "How does a Kalman filter combine predictions and noisy sensor measurements?",
        "reference": "A Kalman filter alternates between a state prediction step using a dynamics model and an update step weighted by the Kalman gain based on process and measurement covariances."
    },
    {
        "id": "q14_reasoning",
        "category": "Reasoning",
        "query": "Why is correlation not sufficient to establish causation between two observed variables?",
        "reference": "Two variables can correlate due to a confounding third variable, reverse causality, or coincidence without one directly causing the other."
    },
    {
        "id": "q15_technical",
        "category": "Technical",
        "query": "Why is bits-per-byte (BPB) preferred over per-token perplexity when comparing language models with different tokenizers?",
        "reference": "Per-token perplexity depends on vocabulary size and token granularity, whereas bits-per-byte normalizes cross-entropy loss by UTF-8 byte length for a tokenizer-independent comparison."
    },
    {
        "id": "q16_factual",
        "category": "Factual QA",
        "query": "What causes ocean tides on Earth?",
        "reference": "Ocean tides are primarily caused by the gravitational pull of the Moon and, to a lesser extent, the Sun, combined with Earth's rotation."
    },
    {
        "id": "q17_technical",
        "category": "Technical",
        "query": "What problem do residual skip connections solve in deep neural networks?",
        "reference": "Residual connections create direct identity paths for gradients during backpropagation, mitigating vanishing gradients and enabling effective optimization of deep architectures."
    },
    {
        "id": "q18_reasoning",
        "category": "Reasoning",
        "query": "A lily pad patch doubles in size every day. If it takes 48 days to cover the entire lake, on which day did it cover half the lake?",
        "reference": "It covered half the lake on day 47, because doubling on day 48 fills the remaining half."
    },
    {
        "id": "q19_factual",
        "category": "Factual QA",
        "query": "How does photosynthesis convert light energy into chemical energy in plants?",
        "reference": "Chlorophyll absorbs light to drive water splitting and ATP/NADPH synthesis in light reactions, which power carbon fixation into glucose during the Calvin cycle."
    },
    {
        "id": "q20_technical",
        "category": "Technical",
        "query": "Explain why hash tables achieve O(1) average-case lookup time and when they degrade to O(n).",
        "reference": "Hash tables map keys directly to bucket indices via a hash function for O(1) expected access, degrading to O(n) when poor hashing or high load factors cause excessive collisions."
    },
    {
        "id": "q21_reasoning",
        "category": "Reasoning",
        "query": "Three boxes are labeled Apples, Oranges, and Mixed, and every label is wrong. Which single box should you sample from to relabel all three?",
        "reference": "Sample from the box labeled Mixed; because its label is wrong it contains only apples or only oranges, which uniquely determines the contents of the other two mislabeled boxes."
    },
    {
        "id": "q22_factual",
        "category": "Factual QA",
        "query": "Why does ice float on liquid water?",
        "reference": "Hydrogen bonding locks water molecules into an open hexagonal crystal lattice when frozen, making ice less dense than liquid water."
    },
    {
        "id": "q23_technical",
        "category": "Technical",
        "query": "What is the difference between a process and a thread in an operating system?",
        "reference": "A process has its own isolated virtual address space and system resources, whereas threads within the same process share memory and file descriptors while maintaining separate execution stacks."
    },
    {
        "id": "q24_reasoning",
        "category": "Reasoning",
        "query": "Explain the birthday paradox: why do only 23 people give over a 50% chance of a shared birthday?",
        "reference": "Because we compare all 253 unique pairs among 23 people rather than matching one fixed date, the probability that all pairs have distinct birthdays drops below 50%."
    },
    {
        "id": "q25_factual",
        "category": "Factual QA",
        "query": "What is the greenhouse effect in Earth's atmosphere?",
        "reference": "Greenhouse gases absorb outgoing longwave infrared radiation emitted by Earth's surface and re-radiate part of it downward, warming the lower atmosphere."
    },
    {
        "id": "q26_technical",
        "category": "Technical",
        "query": "How does the TCP three-way handshake establish a reliable connection?",
        "reference": "The client sends a SYN packet with an initial sequence number, the server replies with SYN-ACK, and the client confirms with ACK to synchronize sequence numbers."
    },
    {
        "id": "q27_reasoning",
        "category": "Reasoning",
        "query": "If a store raises the price of an item by 20% and then discounts the new price by 20%, is the final price equal to the original price?",
        "reference": "No, the final price is 96% of the original price because the 20% discount applies to the higher 120% price."
    },
    {
        "id": "q28_factual",
        "category": "Factual QA",
        "query": "What distinguishes a covalent bond from an ionic bond in chemistry?",
        "reference": "Covalent bonds share electron pairs between atoms with similar electronegativity, whereas ionic bonds form through electrostatic attraction after electron transfer creates oppositely charged ions."
    },
    {
        "id": "q29_technical",
        "category": "Technical",
        "query": "Why does Layer Normalization suit sequence models like Transformers better than Batch Normalization?",
        "reference": "Layer Normalization normalizes across feature dimensions within each token independently, avoiding dependence on batch size or variable sequence lengths."
    },
    {
        "id": "q30_reasoning",
        "category": "Reasoning",
        "query": "Explain the Monty Hall problem and why switching doors increases the winning probability to 2/3.",
        "reference": "Initially the chosen door has a 1/3 chance and the two unchosen doors hold a combined 2/3 chance; when the host reveals a goat among the unchosen doors, that 2/3 probability concentrates on the remaining closed door."
    },
    {
        "id": "q31_factual",
        "category": "Factual QA",
        "query": "How do vaccines train the adaptive immune system without causing full disease?",
        "reference": "Vaccines introduce harmless antigens or genetic instructions for antigens so B and T lymphocytes form immunological memory ready to neutralize the real pathogen."
    },
    {
        "id": "q32_technical",
        "category": "Technical",
        "query": "What is the bias-variance trade-off in supervised machine learning?",
        "reference": "Underfitting models have high bias from overly rigid assumptions, while overly complex models have high variance by fitting training noise; minimizing total error balances both."
    },
    {
        "id": "q33_reasoning",
        "category": "Reasoning",
        "query": "If all A are B, and no B are C, what can be validly concluded about A and C?",
        "reference": "No A are C, because every A belongs to B and B is completely disjoint from C."
    },
    {
        "id": "q34_factual",
        "category": "Factual QA",
        "query": "Why do we see lightning before hearing thunder during a thunderstorm?",
        "reference": "Light travels at roughly 300,000 kilometers per second, reaching observers almost instantaneously, while sound travels through air at about 343 meters per second."
    },
    {
        "id": "q35_technical",
        "category": "Technical",
        "query": "How does Levenshtein edit distance measure similarity between two strings?",
        "reference": "Levenshtein distance counts the minimum number of single-character insertions, deletions, and substitutions required to transform one string into another."
    },
    {
        "id": "q36_reasoning",
        "category": "Reasoning",
        "query": "A snail climbs 3 meters up a 10-meter well each day and slides down 2 meters each night. On which day does it reach the top?",
        "reference": "It reaches the top on day 8, because after 7 full day-night cycles it is at 7 meters and climbs the final 3 meters during day 8 without sliding back."
    },
    {
        "id": "q37_factual",
        "category": "Factual QA",
        "query": "What is plate tectonics and how does it cause earthquakes?",
        "reference": "Earth's lithosphere is divided into moving tectonic plates whose friction and sudden slip along fault boundaries release stored elastic energy as seismic waves."
    },
    {
        "id": "q38_technical",
        "category": "Technical",
        "query": "Why is cosine similarity often preferred over Euclidean distance for comparing high-dimensional text embeddings?",
        "reference": "Cosine similarity measures the angle between vectors independently of magnitude, making comparisons invariant to document length or embedding norm scaling."
    },
    {
        "id": "q39_reasoning",
        "category": "Reasoning",
        "query": "What is survivorship bias, and give one concrete example of how it distorts analysis?",
        "reference": "Survivorship bias occurs when only entities that passed a selection filter are analyzed; for example, inspecting armor damage only on returning aircraft ignores fatal hits on planes that crashed."
    },
    {
        "id": "q40_factual",
        "category": "Factual QA",
        "query": "How do antibiotics differ from antiviral medications in what they treat?",
        "reference": "Antibiotics target bacterial cell walls, ribosomes, or metabolic pathways, whereas viruses lack those structures and require antivirals that inhibit viral replication."
    },
    {
        "id": "q41_technical",
        "category": "Technical",
        "query": "What are the ACID properties in relational database transactions?",
        "reference": "ACID stands for Atomicity (all-or-nothing execution), Consistency (valid state transitions), Isolation (concurrent transaction independence), and Durability (committed persistence)."
    },
    {
        "id": "q42_reasoning",
        "category": "Reasoning",
        "query": "If a fair coin lands on heads five times in a row, what is the probability that the sixth flip is tails?",
        "reference": "The probability is still 50% (0.5), because independent coin flips have no memory of prior outcomes."
    },
    {
        "id": "q43_factual",
        "category": "Factual QA",
        "query": "Why does the sky appear blue during a clear midday?",
        "reference": "Rayleigh scattering by atmospheric molecules scatters shorter blue wavelengths of sunlight much more strongly than longer red wavelengths."
    },
    {
        "id": "q44_technical",
        "category": "Technical",
        "query": "How does Rotary Position Embedding (RoPE) encode token positions in modern Transformers?",
        "reference": "RoPE rotates query and key vectors in 2D subspaces by angles proportional to token position so their dot product depends naturally on relative distance."
    },
    {
        "id": "q45_reasoning",
        "category": "Reasoning",
        "query": "Explain why a diagnostic test with 99% sensitivity and 99% specificity can still have many false positives for a rare disease.",
        "reference": "When disease prevalence is very low, the 1% false-positive rate applied to the huge healthy population outnumbers the true positives from the tiny affected group."
    },
    {
        "id": "q46_factual",
        "category": "Factual QA",
        "query": "What is the function of mitochondria inside eukaryotic cells?",
        "reference": "Mitochondria generate most cellular ATP through oxidative phosphorylation by driving protons across their inner membrane."
    },
    {
        "id": "q47_technical",
        "category": "Technical",
        "query": "Why does gradient clipping stabilize training in recurrent and transformer neural networks?",
        "reference": "Gradient clipping rescales gradients exceeding a norm threshold, preventing exploding parameter updates from destabilizing optimization."
    },
    {
        "id": "q48_reasoning",
        "category": "Reasoning",
        "query": "If two trains 120 km apart travel toward each other at 40 km/h and 20 km/h, how long until they meet?",
        "reference": "They meet in 2 hours because their combined closing speed is 60 km/h across 120 km."
    },
    {
        "id": "q49_factual",
        "category": "Factual QA",
        "query": "How does a solar eclipse differ from a lunar eclipse?",
        "reference": "A solar eclipse occurs when the Moon passes between the Sun and Earth, whereas a lunar eclipse occurs when Earth passes between the Sun and Moon."
    },
    {
        "id": "q50_technical",
        "category": "Technical",
        "query": "What is the purpose of a Bloom filter and what trade-off does it make?",
        "reference": "A Bloom filter is a compact probabilistic bit array that tests set membership in constant time with zero false negatives in exchange for a small controllable false-positive rate."
    }
]

SET1_PILE_HELD_OUT_SAMPLE = (
    "In mathematics, an abelian group, also called a commutative group, is a group in which the result of "
    "applying the group operation to two group elements does not depend on the order in which they are written. "
    "That is, the group operation is commutative. With addition as an operation, the integers and the real numbers "
    "form abelian groups, and the concept of an abelian group may be viewed as an abstraction of these examples."
)

SET2_BABYLM_DEV_SAMPLE = (
    "The little boy walked down the quiet street to buy fresh bread from the corner bakery. "
    "Inside the shop, warm loaves sat cooling on wooden shelves while the baker weighed flour for the afternoon batch. "
    "He counted his coins carefully, thanked the baker, and hurried home before the rain began."
)

SET3_PG19_SAMPLE = (
    "It was a bright, cold day in April, and the clocks were striking thirteen. Winston Smith, his chin nuzzled "
    "into his breast in an effort to escape the vile wind, slipped quickly through the glass doors of Victory Mansions, "
    "though not quickly enough to prevent a swirl of gritty dust from entering along with him. The hallway smelt of "
    "boiled cabbage and old rag mats. At one end of it a coloured poster, too large for indoor display, had been tacked "
    "to the wall. It depicted simply an enormous face, more than a metre wide: the face of a man of about forty-five, "
    "with a heavy black moustache and ruggedly handsome features."
)
