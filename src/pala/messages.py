"""What the farmer hears, as fixed text. Nothing here is AI-generated at run time.

Wet soil holds more of the day's heat. Smoke is left out on purpose: the FAO frost manual does not recommend it.

The farming advice must be reviewed by a KVK or an agronomist before real use.
"""
LANGUAGES = {"hi": "hi-IN", "en": "en-IN"}  # Amazon Polly's Kajal voice speaks both.
CROPS = {"mustard": "सरसों", "potato": "आलू", "chickpea": "चना", "vegetables": "सब्ज़ियों"}
CROPS_EN = {"mustard": "mustard", "potato": "potato", "chickpea": "chickpea", "vegetables": "vegetable"}


def spoken_temperature(celsius):
    degrees = round(celsius)
    if degrees < 0:
        return f"शून्य से {abs(degrees)} डिग्री नीचे"
    return "शून्य डिग्री" if degrees == 0 else f"{degrees} डिग्री"


def spoken_temperature_en(celsius):
    degrees = round(celsius)
    if degrees == 0:
        return "zero degrees"
    number = f"{abs(degrees)} degree{'' if abs(degrees) == 1 else 's'}"
    return f"{number} below zero" if degrees < 0 else number


def alert_speech(lang, village, crop, low, practice=False):
    if lang == "en":
        return (
            "Namaste. " + ("This is only a practice message. " if practice else "This is a frost warning from Halku. ")
            + f"Frost is possible in {village['name']} tonight. "
            f"The air may fall to {spoken_temperature_en(low)}, and leaves get colder than the air. "
            f"Your {CROPS_EN[crop]} crop could be damaged. "
            "If the soil is dry, water the field lightly now, before dark. "
            "If you will water, press the yellow button. If you need help, press the phone button."
        )
    return (
        "राम राम जी। " + ("यह सिर्फ़ अभ्यास का संदेश है। " if practice else "यह हल्कू की पाला चेतावनी है। ")
        + f"आज रात {village['name_hi']} में पाला पड़ने की संभावना है। "
        f"हवा का तापमान {spoken_temperature(low)} तक जा सकता है, और पत्ते हवा से भी ज़्यादा ठंडे हो जाते हैं। "
        f"आपकी {CROPS[crop]} की फसल को नुकसान हो सकता है। "
        "अगर मिट्टी सूखी है, तो अँधेरा होने से पहले अभी हल्की सिंचाई कर लें। "
        "अगर आप सिंचाई करेंगे, तो पीला बटन दबाएँ। मदद चाहिए, तो फ़ोन वाला बटन दबाएँ।"
    )
