"""What the farmer hears, as fixed text. Nothing here is AI-generated at run time.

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


def alert_speech(lang, village, crop, field_low, practice=False):
    if lang == "en":
        return (
            "Namaste. " + ("This is only a practice message. " if practice else "This is a Pala Alert. ")
            + f"Frost is likely in {village['name']} tonight. "
            f"Near the ground it may reach {spoken_temperature_en(field_low)}. "
            f"Your {CROPS_EN[crop]} crop could be damaged. "
            "Irrigate the field lightly this evening. After midnight, make smoke along the edge of the field. "
            "If you will irrigate, press the yellow button. If you need help, press the phone button."
        )
    return (
        "राम राम जी। " + ("यह सिर्फ़ अभ्यास का संदेश है। " if practice else "यह पाला अलर्ट है। ")
        + f"आज रात {village['name_hi']} में पाला पड़ने की संभावना है। "
        f"ज़मीन के पास तापमान {spoken_temperature(field_low)} तक जा सकता है। "
        f"आपकी {CROPS[crop]} की फसल को नुकसान हो सकता है। "
        "आज शाम खेत में हल्की सिंचाई करें। आधी रात के बाद खेत की मेड़ पर धुआँ करें। "
        "अगर आप सिंचाई करेंगे, तो पीला बटन दबाएँ। मदद चाहिए, तो फ़ोन वाला बटन दबाएँ।"
    )
