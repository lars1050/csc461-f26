## TinyML Swipe Classifier: class data collection

Two photocells on an Adafruit Metro 328 record a hand gesture as a 1-second
window of readings. The class collects **swipe left**, **swipe right** and
**hover** windows at several lighting stations, then trains a decision tree and a
tiny neural network on the combined dataset.

Data is collected entirely in the **Arduino IDE Serial Monitor**. Every student
keeps one plain-text file **per station**, named `<username>_<station>.csv` (your Augsburg
username and the station ID, like `larsonam_S2.csv`), pastes each block recorded at that
station into it, and pushes the files to the shared gitlab repo. All data will be  combined into a single dataset used to train the decision tree and ANN.

## The gestures

The two photocells on each rig are marked **L** and **R**. The gestures are defined by
these marks, **not** by your own left and right. That way the direction is the same
no matter which side of the table you sit on.

| Gesture | What to do | The board should print |
|---|---|---|
| `right` | Swipe your hand across the sensors **from L to R** | `darkest first: L` |
| `left`  | Swipe your hand across the sensors **from R to L** | `darkest first: R` |
| `hover` | Lower your hand over **both** sensors, hold still, then lift it straight up | usually `darkest first: both` |

Swipe at a steady pace, so the whole swipe fits in the 1-second window.

## Recording at a station (students)

1. **Run sensor_test/sensor_test.ino** to check the photocells. Upload it, open the Serial
   Monitor at 9600 baud, and follow the prompts: keep your hands away, cover the sensor
   marked **L**, then the one marked **R**. You should see `PASS`. If it says the sensors are
   **SWAPPED** or shows another `PROBLEM`, tell the instructor before recording.
   
3. **Upload the sketch.** Open `swipe_logger/swipe_logger.ino` in the Arduino IDE, choose board **Arduino Uno** and the station's port, and upload.

4. **Set up the Serial Monitor:** 9600 baud, line ending **New Line**, and timestamps **off** (clock icon).
   You should see `# swipe_logger v3`.
   
5. **Start a block** by typing, then pressing Enter:

   ```
   set larsonam S2 right
   ```

   That's your username, the station ID on the sign, and the gesture (`left`, `right`, or `hover`).
   
6. **Make the gesture.** The board describes the window it saw, for example
   `# window: dip L=212 R=198, darkest first: L`. **Check `darkest first`** against the
   table above. If a swipe shows the wrong sensor, type `d` to drop it and do it again.
   Otherwise type `k` to keep it. Repeat until the board says `# block done`.
   
7. **Save the block.** Click the copy icon, paste at the **end** of the file for this station
   (for example `larsonam_S2.csv` at station S2), save, then **clear the Serial Monitor** so
   the next copy doesn't repeat this block.
   
8. Send the next `set` command for the next block.

**One file per station.** When you move to your second station, start a **new** file named
for that station (for example `larsonam_S4.csv`). If a recording at one station goes wrong,
you only redo that station's file; your other file is untouched.

**Your file must be plain text.**

- Windows Notepad: Save as type **All files**, name it like `larsonam_S2.csv`.
- Mac TextEdit: **Format > Make Plain Text** before saving.

The `#` lines can stay in the file; the tools skip them.

## Checking your file

**Before you push, check your files with `validate.py`** (in `data collector sketches/`).
GitLab doesn't check anything, so this is the only check before your data is used. It
runs the same checks as the instructor's combine step and needs only Python 3 (on a Mac,
type `python3`):

```
python validate.py larsonam_S2.csv larsonam_S4.csv
```

- **ERROR** lines mean the file will be left out of the class dataset. Fix them before
  you push. Common causes: the file name doesn't
  match the username or station in your `set` commands (each station's blocks go in that
  station's file), or a block was pasted twice.
- **warning** lines are OK to push with, but worth a look. For example, a gesture with
  fewer than 10 windows at that station.
- A warning like `S3 left: 10 of 10 windows look like right swipes` means the block went
  the wrong way. Either you swiped in the wrong direction (see **The gestures**) or the
  `set` command had the wrong label. Delete that block from your file and record it again.
  If **everyone** at a station gets this warning, the rig's sensors may be swapped; tell
  the instructor.

## Submitting

Once each station file has 1 block per gesture (i.e. 10 rows of sensor readings per gesture), push your station files to the shared gitlab repo https://gitlab.com/augsburg/csc461f26/proj5-tinyml-data. You can push both files together, or each one as you finish it. Change only your own `<username>_<station>.csv` files.

```
git pull
git add larsonam_*.csv
git commit -m "larsonam data"
git push
```

If the push is rejected because someone else pushed first, run `git pull` and then `git push` again.
If you fix a file later, run `validate.py` on it again and push the new version.


<hr>
<hr>

## Training the Model

This part is optional. It trains a decision tree and a tiny neural network on the whole
class's data and turns them into Arduino code. All commands run in a terminal from the top
folder of this repo. On Windows, type `python` where these say `python3`.

### 1. Get the class data

Pull the latest data from the shared GitLab repo, then copy **all** of its `.csv` files into the `data/` folder of this repo

Look at the requirements.txt. If you are missing any of these installs, install the Python packages this one time:

```bash
python3 -m pip install -r requirements.txt
```

### 2. Combine, train and export

You can do this in one step with the shell script, **or** run each step yourself as
described below. Both do the same thing.

**One step:**

```bash
./train_all.sh
```

This uses the default model sizes: a decision tree up to 5 levels deep and a network with 8 hidden neurons. To use other sizes, add them instead, for example

`./train_all.sh --depth 3 --hidden 4`.

(`train_all.sh` needs a bash shell: Terminal on a Mac, or Git Bash on Windows. On Windows,
run it as `PYTHON=python ./train_all.sh`.)

**Step by step:**

1. **Combine** every student's file into one dataset:

   ```bash
   python3 tools/combine.py
   ```

   This writes `combined/swipes_all.csv`. Files that fail validation are left out and listed, and it prints how many windows there are per station and gesture.

2. **Train and test** the models:

   ```bash
   python3 train/evaluate.py
   ```

   This uses the default sizes (tree depth 5, 8 hidden neurons). Run it again with other sizes to compare, for example `python3 train/evaluate.py --depth 3 --hidden 4`, and pick the smallest models that still score well.

   Each model is scored only on data it never trained on. **Leave one student out** trains on everyone else and tests on one student: does it work for a new person? **Leave one station out** does the same with stations: does it work in lighting it has never seen? The **rule** column is a hand-written baseline ("which sensor went dark first?") that the models should beat. At the end it prints the decision tree as text. Nothing is saved; this step is for choosing model sizes.

3. **Export** the final models, trained on all the data:

   ```bash
   python3 train/export.py
   ```

   Run it **once**, with the same sizes you chose in step 2. With the defaults, use the command above. With other sizes, add them instead, for example
   
   `python3 train/export.py --depth 3 --hidden 4`. 
   
   Running it again replaces the previous export.

   This writes `swipe_classifier/model_tree.h` (the tree as nested `if` statements) and
   `swipe_classifier/model_ann.h` (the network's weights and a short function that runs
   it), replacing the ones that came with the repo.

### 3. Run the model on the board

Open `swipe_classifier/swipe_classifier.ino` in the Arduino IDE. Set `USE_ANN` to `0` for the decision tree or `1` for the neural network, then upload and open the Serial Monitor at 9600 baud. Each gesture prints `-> LEFT`, `-> RIGHT` or `-> HOVER` and how long the prediction took.
