window.calculatorViewOnly = new URLSearchParams(location.search).get("viewOnly") === "1";

window.addEventListener("message", function (event) {
    if (event.source !== window.parent || event.data.type !== "poker-profiles") return;
    const profiles = event.data.profiles || [];
    for (const id of ["playerName", "quickPlayerName"]) {
        let field = document.getElementById(id);
        if (!field) continue;
        if (field.tagName !== "SELECT") {
            const select = document.createElement("select");
            select.id = id;
            select.setAttribute("aria-label", "Select profile");
            field.replaceWith(select);
            field = select;
        }
        const signature = JSON.stringify(profiles);
        if (field.dataset.profiles === signature) continue;
        const selected = field.value;
        field.replaceChildren(new Option("Select a profile", ""));
        profiles.forEach(name => field.add(new Option(name, name)));
        field.value = profiles.includes(selected) ? selected : "";
        field.dataset.profiles = signature;
        if (typeof syncProfileChoices === "function") syncProfileChoices();
    }
});

window.addEventListener("load", function () {
    if (!window.calculatorViewOnly) return;
    document.querySelector(".app").inert = true;
    const notice = document.createElement("p");
    notice.textContent = "Today's Poker Night — View only";
    notice.style.cssText = "text-align:center;padding:12px;margin:0;background:#222;color:white";
    document.body.prepend(notice);
});

// =========================================
// GLOBAL VARIABLES
// =========================================

let gameType = null;

let players = [];

let currentDifference = 0;

let isLoadingSavedGame = false;


// Name used inside browser localStorage
const STORAGE_KEY = "pokerNightSavedGame";



// =========================================
// PAGE NAVIGATION
// =========================================

function showPage(pageNumber) {

    document
        .querySelectorAll(".page")
        .forEach(function (page) {

            page.classList.remove("active");

        });


    const targetPage =
        document.getElementById(
            "page" + pageNumber
        );


    if (targetPage) {

        targetPage.classList.add("active");

    }


    window.scrollTo({
        top: 0,
        behavior: "smooth"
    });


    /*
        Save the current page.

        But don't save while we're still
        restoring an old saved game.
    */

    if (!isLoadingSavedGame) {

        saveGame();

    }
}



// =========================================
// GET CURRENT PAGE
// =========================================

function getCurrentPage() {

    const activePage =
        document.querySelector(
            ".page.active"
        );


    if (!activePage) {

        return 1;

    }


    const number =
        Number(
            activePage.id.replace(
                "page",
                ""
            )
        );


    if (!Number.isFinite(number)) {

        return 1;

    }


    return number;
}



// =========================================
// SELECT GAME
// =========================================

function selectGame(type) {

    gameType = type;


    /*
        If selecting a brand new game type,
        reset player data from an unfinished
        previous selection screen.
    */

    saveGame();


    showPage(2);
}



// =========================================
// GET STARTING BUY IN
// =========================================

function getDefaultBuyIn() {

    if (gameType === 1) {

        return 100;

    }


    if (gameType === 2) {

        return 50;

    }


    if (gameType === 4) {

        return 25;

    }


    if (gameType === 5) {

        return 20;

    }


    return 0;
}



// =========================================
// GAME DESCRIPTION
// =========================================

function getGameDescription() {

    if (gameType === 1) {

        return "RM100 = 100 Chips • RM1 = 1 Chip";

    }


    if (gameType === 2) {

        return "Divided by 2 • RM50 = 100 Chips";

    }


    if (gameType === 4) {

        return "Divided by 4 • RM25 = 100 Chips";

    }


    if (gameType === 5) {

        return "Divided by 5 • RM20 = 100 Chips";

    }


    return "";
}



// =========================================
// ADD PLAYER
// =========================================

function addPlayer() {

    const input =
        document.getElementById(
            "playerName"
        );


    const name =
        input.value.trim();


    if (name === "") {

        return;

    }


    if (playerAlreadyExists(name)) {

        alert(
            "This player is already added."
        );

        return;

    }


    players.push({

        name: name,

        buyIn: 0,

        chips: "",

        cashOut: 0,

        profitLoss: 0,

        adjustment: 0,

        finalProfitLoss: 0

    });


    input.value = "";


    displayPlayerList();


    saveGame();


    input.focus();
}



// =========================================
// CHECK DUPLICATE PLAYER
// =========================================

function playerAlreadyExists(name) {

    return players.some(
        function (player) {

            return (
                player.name.toLowerCase()
                ===
                name.toLowerCase()
            );

        }
    );
}



// =========================================
// DISPLAY PLAYER LIST
// =========================================

function syncProfileChoices() {
    for (const id of ["playerName", "quickPlayerName"]) {
        const select = document.getElementById(id);
        if (!select || select.tagName !== "SELECT") continue;
        for (const option of select.options) {
            option.disabled = Boolean(option.value) && players.some(
                player => player.name.toLowerCase() === option.value.toLowerCase()
            );
        }
        if (select.selectedOptions[0]?.disabled) select.value = "";
    }
}

function displayPlayerList() {
    syncProfileChoices();

    const list =
        document.getElementById(
            "playerList"
        );


    list.innerHTML = "";


    players.forEach(
        function (player, index) {

            const row =
                document.createElement(
                    "div"
                );


            row.className =
                "player-row";


            row.innerHTML = `

                <div class="player-number">

                    <div class="number-circle">
                        ${index + 1}
                    </div>

                    <span class="player-name">
                        ${escapeHTML(player.name)}
                    </span>

                </div>


                <button
                    class="remove-button"
                    onclick="removePlayer(${index})"
                >
                    Remove
                </button>

            `;


            list.appendChild(row);

        }
    );


    document
        .getElementById(
            "continueButton"
        )
        .disabled =
        players.length === 0;
}



// =========================================
// REMOVE PLAYER
// =========================================

function removePlayer(index) {

    players.splice(
        index,
        1
    );


    displayPlayerList();


    saveGame();
}



// =========================================
// CONTINUE TO GAME
// =========================================

function goToGame() {

    if (players.length === 0) {

        alert(
            "Please add at least one player."
        );

        return;

    }


    const defaultBuyIn =
        getDefaultBuyIn();


    players.forEach(
        function (player) {

            if (player.buyIn === 0) {

                player.buyIn =
                    defaultBuyIn;

            }

        }
    );


    document
        .getElementById(
            "gameTypeText"
        )
        .textContent =
        getGameDescription();


    displayGamePlayers();


    saveGame();


    showPage(3);
}



// =========================================
// SAVE CURRENT CHIP INPUTS
// =========================================

function saveCurrentChipInputs() {

    players.forEach(
        function (player, index) {

            const input =
                document.getElementById(
                    "chips-" + index
                );


            /*
                If we're not on Page 3,
                these inputs may not exist.
            */

            if (!input) {

                return;

            }


            if (input.value === "") {

                player.chips = "";

            }

            else {

                const value =
                    Number(input.value);


                if (
                    Number.isFinite(value)
                    &&
                    value >= 0
                ) {

                    player.chips =
                        value;

                }

            }

        }
    );
}



// =========================================
// DISPLAY GAME PLAYERS
// =========================================

function displayGamePlayers() {
    syncProfileChoices();

    const container =
        document.getElementById(
            "gamePlayerList"
        );


    container.innerHTML = "";


    players.forEach(
        function (player, index) {

            const card =
                document.createElement(
                    "div"
                );


            card.className =
                "game-player-card";


            let chipValue = "";


            if (
                player.chips !== ""
                &&
                player.chips !== null
                &&
                player.chips !== undefined
            ) {

                chipValue =
                    player.chips;

            }


            card.innerHTML = `

                <div class="player-card-header">

                    ${escapeHTML(player.name)}

                </div>


                <span class="buyin-label">
                    Buy In
                </span>


                <div class="buyin-row">


                    <button
                        class="minus-button"
                        onclick="decreaseBuyIn(${index})"
                        aria-label="Decrease buy in"
                    >
                        −
                    </button>


                    <div
                        class="buyin-amount"
                        id="buyin-${index}"
                    >
                        RM${formatMoney(player.buyIn)}
                    </div>


                    <button
                        class="plus-button"
                        onclick="increaseBuyIn(${index})"
                        aria-label="Increase buy in"
                    >
                        +
                    </button>


                </div>


                <label
                    class="chip-label"
                    for="chips-${index}"
                >
                    Final Total Chips
                </label>


                <input
                    id="chips-${index}"
                    class="chip-input"
                    type="number"
                    min="0"
                    step="any"
                    inputmode="decimal"
                    placeholder="Enter Total Chips"
                    value="${chipValue}"
                    oninput="chipInputChanged(${index})"
                >

            `;


            container.appendChild(card);

        }
    );
}



// =========================================
// CHIP INPUT CHANGED
// AUTO SAVE
// =========================================

function chipInputChanged(index) {

    const input =
        document.getElementById(
            "chips-" + index
        );


    if (!input) {

        return;

    }


    if (input.value === "") {

        players[index].chips = "";

    }

    else {

        const value =
            Number(input.value);


        if (
            Number.isFinite(value)
            &&
            value >= 0
        ) {

            players[index].chips =
                value;

        }

    }


    saveGame();
}



// =========================================
// INCREASE BUY IN
// =========================================

function increaseBuyIn(index) {

    const amount =
        getDefaultBuyIn();


    players[index].buyIn +=
        amount;


    updateBuyInDisplay(index);


    saveGame();
}



// =========================================
// DECREASE BUY IN
// =========================================

function decreaseBuyIn(index) {

    const amount =
        getDefaultBuyIn();


    /*
        Do not allow a player below
        the minimum starting buy-in.
    */

    if (
        players[index].buyIn
        <=
        amount
    ) {

        return;

    }


    players[index].buyIn -=
        amount;


    updateBuyInDisplay(index);


    saveGame();
}



// =========================================
// UPDATE BUY IN DISPLAY
// =========================================

function updateBuyInDisplay(index) {

    const display =
        document.getElementById(
            "buyin-" + index
        );


    if (!display) {

        return;

    }


    display.textContent =
        "RM"
        +
        formatMoney(
            players[index].buyIn
        );
}



// =========================================
// OPEN ADD NEW PLAYER
// =========================================

function openAddNewPlayer() {

    saveCurrentChipInputs();


    saveGame();


    const box =
        document.getElementById(
            "quickAddPlayerBox"
        );


    box.classList.remove(
        "hidden"
    );


    document
        .getElementById(
            "quickPlayerName"
        )
        .focus();
}



// =========================================
// CLOSE ADD NEW PLAYER
// =========================================

function closeAddNewPlayer() {

    const box =
        document.getElementById(
            "quickAddPlayerBox"
        );


    const input =
        document.getElementById(
            "quickPlayerName"
        );


    box.classList.add(
        "hidden"
    );


    input.value = "";
}



// =========================================
// QUICK ADD NEW PLAYER
// =========================================

function quickAddPlayer() {

    saveCurrentChipInputs();


    const input =
        document.getElementById(
            "quickPlayerName"
        );


    const name =
        input.value.trim();


    if (name === "") {

        return;

    }


    if (playerAlreadyExists(name)) {

        alert(
            "This player is already added."
        );

        return;

    }


    players.push({

        name: name,

        buyIn: getDefaultBuyIn(),

        chips: "",

        cashOut: 0,

        profitLoss: 0,

        adjustment: 0,

        finalProfitLoss: 0

    });


    input.value = "";


    closeAddNewPlayer();


    displayGamePlayers();


    saveGame();
}



// =========================================
// CONVERT CHIPS TO RM
// =========================================

function chipsToCash(chips) {

    if (gameType === 1) {

        return chips;

    }


    if (gameType === 2) {

        return chips / 2;

    }


    if (gameType === 4) {

        return chips / 4;

    }


    if (gameType === 5) {

        return chips / 5;

    }


    return 0;
}



// =========================================
// CALCULATE RESULTS
// =========================================

function calculateResults() {

    let totalBuyIn = 0;

    let totalCashOut = 0;



    for (
        let index = 0;
        index < players.length;
        index++
    ) {

        const input =
            document.getElementById(
                "chips-" + index
            );


        if (!input) {

            continue;

        }


        if (input.value === "") {

            alert(
                "Please enter final chips for "
                +
                players[index].name
            );


            input.focus();


            return;

        }


        const chipAmount =
            Number(input.value);


        if (
            !Number.isFinite(chipAmount)
            ||
            chipAmount < 0
        ) {

            alert(
                "Please enter a valid chip amount for "
                +
                players[index].name
            );


            input.focus();


            return;

        }


        players[index].chips =
            chipAmount;

    }



    players.forEach(
        function (player) {

            player.cashOut =
                roundMoney(
                    chipsToCash(
                        player.chips
                    )
                );


            player.profitLoss =
                roundMoney(
                    player.cashOut
                    -
                    player.buyIn
                );


            player.adjustment = 0;


            player.finalProfitLoss =
                player.profitLoss;


            totalBuyIn =
                roundMoney(
                    totalBuyIn
                    +
                    player.buyIn
                );


            totalCashOut =
                roundMoney(
                    totalCashOut
                    +
                    player.cashOut
                );

        }
    );



    currentDifference =
        roundMoney(
            totalCashOut
            -
            totalBuyIn
        );


    displayResults(
        totalBuyIn,
        totalCashOut
    );


    saveGame();


    showPage(4);
}



// =========================================
// DISPLAY ORIGINAL RESULTS
// =========================================

function displayResults(
    totalBuyIn,
    totalCashOut
) {

    const table =
        document.getElementById(
            "resultTable"
        );


    table.innerHTML = "";


    players.forEach(
        function (player) {

            const row =
                document.createElement(
                    "tr"
                );


            row.innerHTML = `

                <td>
                    ${escapeHTML(player.name)}
                </td>


                <td>
                    ${formatMoney(player.buyIn)}
                </td>


                <td>
                    ${formatMoney(player.cashOut)}
                </td>


                <td
                    class="${getPLClass(player.profitLoss)}"
                >
                    ${formatPL(player.profitLoss)}
                </td>

            `;


            table.appendChild(row);

        }
    );



    document
        .getElementById(
            "totalBuyIn"
        )
        .textContent =
        "RM"
        +
        formatMoney(totalBuyIn);



    document
        .getElementById(
            "totalCashOut"
        )
        .textContent =
        "RM"
        +
        formatMoney(totalCashOut);



    document
        .getElementById(
            "difference"
        )
        .textContent =
        "RM"
        +
        formatMoney(
            Math.abs(
                currentDifference
            )
        );



    updateBalanceStatus();
}



// =========================================
// UPDATE BALANCE STATUS
// =========================================

function updateBalanceStatus() {

    const status =
        document.getElementById(
            "balanceStatus"
        );


    const actions =
        document.getElementById(
            "notBalancedActions"
        );


    const editButton =
        document.getElementById(
            "balancedEditButton"
        );



    if (
        Math.abs(currentDifference)
        < 0.005
    ) {

        status.className =
            "balance-status balanced";


        status.innerHTML = `

            ✓ BALANCED

            <span class="balance-small">
                All money is accounted for.
            </span>

        `;


        actions.classList.add(
            "hidden"
        );


        editButton.classList.remove(
            "hidden"
        );


        return;

    }



    status.className =
        "balance-status not-balanced";


    actions.classList.remove(
        "hidden"
    );


    editButton.classList.add(
        "hidden"
    );



    if (currentDifference < 0) {

        const missing =
            Math.abs(
                currentDifference
            );


        status.innerHTML = `

            ✕ NOT BALANCED

            <span class="balance-small">

                RM${formatMoney(missing)} MISSING

                <br><br>

                Recalculate the chips first if needed.

                <br>

                If the count is confirmed,
                divide the shortage proportionally
                so the losers pay less.

            </span>

        `;

    }


    else {

        status.innerHTML = `

            ✕ NOT BALANCED

            <span class="balance-small">

                RM${formatMoney(currentDifference)} EXTRA

                <br><br>

                Recalculate the chips first if needed.

                <br>

                If the count is confirmed,
                divide the extra proportionally
                so the winners receive less.

            </span>

        `;

    }
}



// =========================================
// BACK TO GAME
// =========================================

function backToGame() {

    document
        .getElementById(
            "gameTypeText"
        )
        .textContent =
        getGameDescription();


    displayGamePlayers();


    showPage(3);
}



// =========================================
// DIVIDE PROPORTIONALLY
// =========================================

function divideProportionally() {

    const difference =
        Math.abs(
            currentDifference
        );


    if (difference < 0.005) {

        return;

    }



    if (currentDifference < 0) {

        const success =
            divideMissingAmongLosers(
                difference
            );


        if (!success) {

            return;

        }

    }


    else {

        const success =
            divideExtraAmongWinners(
                difference
            );


        if (!success) {

            return;

        }

    }



    displayAdjustedResults();


    saveGame();


    showPage(5);
}



// =========================================
// MISSING MONEY
// LOSERS PAY LESS
// =========================================

function divideMissingAmongLosers(
    missingAmount
) {

    const losers =
        players.filter(
            function (player) {

                return player.profitLoss < 0;

            }
        );


    let totalLoss = 0;


    losers.forEach(
        function (player) {

            totalLoss =
                roundMoney(
                    totalLoss
                    +
                    Math.abs(
                        player.profitLoss
                    )
                );

        }
    );


    if (totalLoss <= 0) {

        alert(
            "There are no losing players to adjust."
        );

        return false;

    }



    players.forEach(
        function (player) {

            player.adjustment = 0;

            player.finalProfitLoss =
                player.profitLoss;

        }
    );



    let distributed = 0;


    losers.forEach(
        function (player, index) {

            let adjustment;


            if (
                index
                ===
                losers.length - 1
            ) {

                adjustment =
                    roundMoney(
                        missingAmount
                        -
                        distributed
                    );

            }

            else {

                adjustment =
                    roundMoney(

                        (
                            Math.abs(
                                player.profitLoss
                            )
                            /
                            totalLoss
                        )

                        *

                        missingAmount

                    );


                distributed =
                    roundMoney(
                        distributed
                        +
                        adjustment
                    );

            }


            player.adjustment =
                adjustment;


            player.finalProfitLoss =
                roundMoney(

                    player.profitLoss
                    +
                    adjustment

                );

        }
    );



    document
        .getElementById(
            "adjustmentDescription"
        )
        .innerHTML = `

            <strong>
                RM${formatMoney(missingAmount)} Missing
            </strong>

            <br><br>

            The losers now pay less
            proportionally based on the
            size of each player's loss.

        `;


    return true;
}



// =========================================
// EXTRA MONEY
// WINNERS RECEIVE LESS
// =========================================

function divideExtraAmongWinners(
    extraAmount
) {

    const winners =
        players.filter(
            function (player) {

                return player.profitLoss > 0;

            }
        );


    let totalProfit = 0;


    winners.forEach(
        function (player) {

            totalProfit =
                roundMoney(
                    totalProfit
                    +
                    player.profitLoss
                );

        }
    );


    if (totalProfit <= 0) {

        alert(
            "There are no winning players to adjust."
        );

        return false;

    }



    players.forEach(
        function (player) {

            player.adjustment = 0;

            player.finalProfitLoss =
                player.profitLoss;

        }
    );



    let distributed = 0;


    winners.forEach(
        function (player, index) {

            let deduction;


            if (
                index
                ===
                winners.length - 1
            ) {

                deduction =
                    roundMoney(
                        extraAmount
                        -
                        distributed
                    );

            }

            else {

                deduction =
                    roundMoney(

                        (
                            player.profitLoss
                            /
                            totalProfit
                        )

                        *

                        extraAmount

                    );


                distributed =
                    roundMoney(
                        distributed
                        +
                        deduction
                    );

            }


            player.adjustment =
                -deduction;


            player.finalProfitLoss =
                roundMoney(

                    player.profitLoss
                    -
                    deduction

                );

        }
    );



    document
        .getElementById(
            "adjustmentDescription"
        )
        .innerHTML = `

            <strong>
                RM${formatMoney(extraAmount)} Extra
            </strong>

            <br><br>

            The winners now receive less
            proportionally based on the
            size of each player's profit.

        `;


    return true;
}



// =========================================
// DISPLAY ADJUSTED RESULTS
// =========================================

function displayAdjustedResults() {

    const table =
        document.getElementById(
            "adjustedResultTable"
        );


    table.innerHTML = "";


    let finalProfit = 0;

    let finalLoss = 0;



    players.forEach(
        function (player) {

            const row =
                document.createElement(
                    "tr"
                );


            let adjustmentText =
                "0.00";


            let adjustmentClass =
                "neutral";


            if (player.adjustment > 0) {

                adjustmentText =
                    "+"
                    +
                    formatMoney(
                        player.adjustment
                    );


                adjustmentClass =
                    "adjustment-positive";

            }


            else if (
                player.adjustment < 0
            ) {

                adjustmentText =
                    "-"
                    +
                    formatMoney(
                        Math.abs(
                            player.adjustment
                        )
                    );


                adjustmentClass =
                    "adjustment-negative";

            }



            row.innerHTML = `

                <td>
                    ${escapeHTML(player.name)}
                </td>


                <td
                    class="${getPLClass(player.profitLoss)}"
                >
                    ${formatPL(player.profitLoss)}
                </td>


                <td
                    class="${adjustmentClass}"
                >
                    ${adjustmentText}
                </td>


                <td
                    class="${getPLClass(player.finalProfitLoss)}"
                >
                    ${formatPL(player.finalProfitLoss)}
                </td>

            `;


            table.appendChild(row);



            if (
                player.finalProfitLoss > 0
            ) {

                finalProfit =
                    roundMoney(
                        finalProfit
                        +
                        player.finalProfitLoss
                    );

            }


            else if (
                player.finalProfitLoss < 0
            ) {

                finalLoss =
                    roundMoney(
                        finalLoss
                        +
                        Math.abs(
                            player.finalProfitLoss
                        )
                    );

            }

        }
    );



    const finalDifference =
        roundMoney(
            finalProfit
            -
            finalLoss
        );



    document
        .getElementById(
            "adjustedDifference"
        )
        .textContent =
        "RM"
        +
        formatMoney(
            Math.abs(
                currentDifference
            )
        );



    document
        .getElementById(
            "finalProfit"
        )
        .textContent =
        "RM"
        +
        formatMoney(
            finalProfit
        );



    document
        .getElementById(
            "finalLoss"
        )
        .textContent =
        "RM"
        +
        formatMoney(
            finalLoss
        );



    document
        .getElementById(
            "finalDifference"
        )
        .textContent =
        "RM"
        +
        formatMoney(
            Math.abs(
                finalDifference
            )
        );



    const status =
        document.getElementById(
            "adjustedBalanceStatus"
        );


    if (
        Math.abs(finalDifference)
        < 0.01
    ) {

        status.className =
            "balance-status balanced";


        status.innerHTML = `

            ✓ BALANCED AFTER ADJUSTMENT

            <span class="balance-small">

                Total profit RM${formatMoney(finalProfit)}
                equals total loss RM${formatMoney(finalLoss)}.

            </span>

        `;

    }


    else {

        status.className =
            "balance-status not-balanced";


        status.innerHTML = `

            ✕ ROUNDING DIFFERENCE

            <span class="balance-small">

                RM${formatMoney(
                    Math.abs(
                        finalDifference
                    )
                )}
                still remains.

            </span>

        `;

    }
}



// =========================================
// PROFIT / LOSS CSS
// =========================================

function getPLClass(value) {

    if (value > 0.004) {

        return "profit";

    }


    if (value < -0.004) {

        return "loss";

    }


    return "neutral";
}



// =========================================
// FORMAT PROFIT / LOSS
// =========================================

function formatPL(value) {

    const rounded =
        roundMoney(value);


    if (rounded > 0) {

        return "+"
            +
            formatMoney(
                rounded
            );

    }


    if (rounded < 0) {

        return "-"
            +
            formatMoney(
                Math.abs(
                    rounded
                )
            );

    }


    return "0.00";
}



// =========================================
// FORMAT MONEY
// =========================================

function formatMoney(value) {

    const number =
        Number(value);


    if (!Number.isFinite(number)) {

        return "0.00";

    }


    return number.toFixed(2);
}



// =========================================
// ROUND TO 2 DECIMAL PLACES
// =========================================

function roundMoney(value) {

    return Math.round(

        (
            Number(value)
            +
            Number.EPSILON
        )

        *

        100

    )

    /

    100;
}



// =========================================
// ESCAPE PLAYER NAME
// =========================================

function escapeHTML(text) {

    const div =
        document.createElement(
            "div"
        );


    div.textContent =
        text;


    return div.innerHTML;
}



// =========================================
// SAVE GAME TO LOCAL STORAGE
// =========================================

function saveGame() {
    if (window.calculatorViewOnly || window.gameEnded) return;

    /*
        Save any chip values currently
        typed into Page 3 first.
    */

    saveCurrentChipInputs();


    const gameData = {

        gameType:
            gameType,

        players:
            players,

        currentDifference:
            currentDifference,

        currentPage:
            getCurrentPage()

    };


    try {

        localStorage.setItem(
            STORAGE_KEY,
            JSON.stringify(
                gameData
            )
        );

    }

    catch (error) {

        console.error(
            "Unable to save poker game:",
            error
        );

    }
}



// =========================================
// LOAD SAVED GAME
// =========================================

function loadGame() {

    let savedGame;


    try {

        savedGame =
            localStorage.getItem(
                STORAGE_KEY
            );

    }

    catch (error) {

        console.error(
            "Unable to access saved game:",
            error
        );


        return;

    }


    /*
        No saved game.
        Start normally.
    */

    if (!savedGame) {

        return;

    }


    try {

        isLoadingSavedGame = true;


        const gameData =
            JSON.parse(
                savedGame
            );



        gameType =
            gameData.gameType
            ??
            null;



        players =
            Array.isArray(
                gameData.players
            )
            ?
            gameData.players
            :
            [];



        currentDifference =
            Number(
                gameData.currentDifference
            )
            ||
            0;



        let savedPage =
            Number(
                gameData.currentPage
            )
            ||
            1;



        /*
            Make sure every player has
            all required properties.

            This also helps if you previously
            saved a game using an older version.
        */

        players =
            players.map(
                function (player) {

                    return {

                        name:
                            String(
                                player.name
                                ??
                                ""
                            ),

                        buyIn:
                            Number(
                                player.buyIn
                            )
                            ||
                            0,

                        chips:
                            player.chips === ""
                            ?
                            ""
                            :
                            Number(
                                player.chips
                            )
                            ||
                            0,

                        cashOut:
                            Number(
                                player.cashOut
                            )
                            ||
                            0,

                        profitLoss:
                            Number(
                                player.profitLoss
                            )
                            ||
                            0,

                        adjustment:
                            Number(
                                player.adjustment
                            )
                            ||
                            0,

                        finalProfitLoss:
                            Number(
                                player.finalProfitLoss
                            )
                            ||
                            0

                    };

                }
            );



        // Rebuild Page 2

        displayPlayerList();



        // Rebuild game information

        if (gameType !== null) {

            document
                .getElementById(
                    "gameTypeText"
                )
                .textContent =
                getGameDescription();

        }



        /*
            Rebuild Page 3 if a game
            has already started.
        */

        if (
            gameType !== null
            &&
            players.length > 0
        ) {

            displayGamePlayers();

        }



        /*
            Rebuild calculated result
            for Page 4 or Page 5.
        */

        if (
            savedPage === 4
            ||
            savedPage === 5
        ) {

            let totalBuyIn = 0;

            let totalCashOut = 0;


            players.forEach(
                function (player) {

                    totalBuyIn =
                        roundMoney(
                            totalBuyIn
                            +
                            player.buyIn
                        );


                    totalCashOut =
                        roundMoney(
                            totalCashOut
                            +
                            player.cashOut
                        );

                }
            );


            currentDifference =
                roundMoney(
                    totalCashOut
                    -
                    totalBuyIn
                );


            displayResults(
                totalBuyIn,
                totalCashOut
            );

        }



        /*
            Rebuild proportional result
            if refreshed on Page 5.
        */

        if (savedPage === 5) {

            rebuildAdjustmentDescription();


            displayAdjustedResults();

        }



        /*
            Safety check.

            Don't restore impossible pages.
        */

        if (
            savedPage < 1
            ||
            savedPage > 5
        ) {

            savedPage = 1;

        }


        if (
            savedPage >= 2
            &&
            gameType === null
        ) {

            savedPage = 1;

        }


        if (
            savedPage >= 3
            &&
            players.length === 0
        ) {

            savedPage = 2;

        }



        showPage(
            savedPage
        );


        isLoadingSavedGame = false;

    }

    catch (error) {

        isLoadingSavedGame = false;


        console.error(
            "Unable to restore saved poker game:",
            error
        );

    }
}



// =========================================
// REBUILD ADJUSTMENT MESSAGE
// =========================================

function rebuildAdjustmentDescription() {

    const amount =
        Math.abs(
            currentDifference
        );


    if (currentDifference < 0) {

        document
            .getElementById(
                "adjustmentDescription"
            )
            .innerHTML = `

                <strong>
                    RM${formatMoney(amount)} Missing
                </strong>

                <br><br>

                The losers now pay less
                proportionally based on the
                size of each player's loss.

            `;

    }


    else if (currentDifference > 0) {

        document
            .getElementById(
                "adjustmentDescription"
            )
            .innerHTML = `

                <strong>
                    RM${formatMoney(amount)} Extra
                </strong>

                <br><br>

                The winners now receive less
                proportionally based on the
                size of each player's profit.

            `;

    }
}



// =========================================
// CLEAR SAVED GAME
// =========================================

function clearSavedGame() {

    try {

        localStorage.removeItem(
            STORAGE_KEY
        );

    }

    catch (error) {

        console.error(
            "Unable to clear saved game:",
            error
        );

    }
}



// =========================================
// NEW GAME
// =========================================

function saveCurrentBuyIns() {
    window.parent.postMessage({
        type: "poker-buyins",
        players: players.map(player => ({name: player.name, buyIn: player.buyIn}))
    }, "*");
}

function endGame() {
    const adjusted = document.getElementById("page5").classList.contains("active");
    const results = players.map(player => {
        const grossProfit = adjusted ? player.finalProfitLoss : player.profitLoss;
        const houseCut = Math.round(Math.max(0, grossProfit) * 0.05 * 100) / 100;
        const netProfit = Math.round((grossProfit - houseCut) * 100) / 100;
        return {
            name: player.name,
            buyIn: player.buyIn,
            cashOut: Math.round((player.buyIn + netProfit) * 100) / 100,
            profitLoss: netProfit,
            houseCut
        };
    });
    window.gameEnded = true;
    window.parent.postMessage({type: "poker-game-ended", results}, "*");
    clearSavedGame();
}

function newGame() {

    const confirmed =
        confirm(
            "Start a new poker night?\n\n"
            +
            "Current game data will be cleared."
        );


    if (!confirmed) {

        return;

    }



    /*
        Remove localStorage FIRST.
    */

    clearSavedGame();



    gameType = null;

    players = [];

    currentDifference = 0;
    syncProfileChoices();



    document
        .getElementById(
            "playerList"
        )
        .innerHTML = "";



    document
        .getElementById(
            "gamePlayerList"
        )
        .innerHTML = "";



    document
        .getElementById(
            "resultTable"
        )
        .innerHTML = "";



    document
        .getElementById(
            "adjustedResultTable"
        )
        .innerHTML = "";



    document
        .getElementById(
            "continueButton"
        )
        .disabled = true;



    document
        .getElementById(
            "playerName"
        )
        .value = "";



    document
        .getElementById(
            "quickPlayerName"
        )
        .value = "";



    document
        .getElementById(
            "quickAddPlayerBox"
        )
        .classList.add(
            "hidden"
        );



    /*
        Manually move to Page 1.

        We temporarily prevent showPage()
        from immediately saving another
        empty record.
    */

    isLoadingSavedGame = true;


    showPage(1);


    isLoadingSavedGame = false;
}



// =========================================
// ENTER KEY - ADD PLAYER
// =========================================

document
    .getElementById(
        "playerName"
    )
    .addEventListener(
        "keydown",
        function (event) {

            if (
                event.key === "Enter"
            ) {

                addPlayer();

            }

        }
    );



// =========================================
// ENTER KEY - QUICK ADD PLAYER
// =========================================

document
    .getElementById(
        "quickPlayerName"
    )
    .addEventListener(
        "keydown",
        function (event) {

            if (
                event.key === "Enter"
            ) {

                quickAddPlayer();

            }

        }
    );



// =========================================
// EXTRA SAFETY SAVE BEFORE PAGE CLOSE
// =========================================

window.addEventListener(
    "beforeunload",
    function () {

        if (!isLoadingSavedGame) {

            saveGame();

        }

    }
);



// =========================================
// LOAD SAVED GAME WHEN WEBSITE OPENS
// =========================================

window.addEventListener(
    "load",
    function () {

        loadGame();

    }
);
