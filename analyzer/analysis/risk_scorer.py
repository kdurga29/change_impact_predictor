def calculate_risk(distance, dependent_count):

    score = 0

    # Distance
    if distance == 1:
        score += 50
    elif distance == 2:
        score += 30
    else:
        score += 10

    # Number of dependents
    if dependent_count >= 10:
        score += 40
    elif dependent_count >= 5:
        score += 30
    elif dependent_count >= 2:
        score += 20
    else:
        score += 10

    # Risk level
    if score >= 70:
        level = "HIGH"
    elif score >= 40:
        level = "MEDIUM"
    else:
        level = "LOW"

    return {
        "score": score,
        "level": level
    }


if __name__ == "__main__":

    result = calculate_risk(
        distance=1,
        dependent_count=3
    )

    print(result)