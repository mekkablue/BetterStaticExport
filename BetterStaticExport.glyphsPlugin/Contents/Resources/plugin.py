# encoding: utf-8

###########################################################################################################
#
#
# General Plugin
#
# Post-processes statically exported fonts (OTF, TTF, WOFF, WOFF2) and rebuilds
# name IDs 1 and 2 (RIBBI) from name IDs 16 and 17.
#
# Read the docs:
# https://github.com/schriftgestalt/GlyphsSDK/tree/master/Python%20Templates/General%20Plugin
#
#
###########################################################################################################

import objc
import os
from fontTools import ttLib
from fontTools.ttLib import newTable
from GlyphsApp import Glyphs, DOCUMENTEXPORTED, FILE_MENU, INSTANCETYPESINGLE
from GlyphsApp.plugins import GeneralPlugin
from AppKit import NSMenuItem, NSImage

fontExtensions = (".otf", ".ttf", ".woff", ".woff2")

# name IDs
familyNameID = 1
styleNameID = 2
fullNameID = 4
typographicFamilyNameID = 16
typographicStyleNameID = 17

# words in name ID 17 that make a style Italic in RIBBI terms
italicWords = ("italic", "oblique")

# words that, in front of ‘Bold’, make a different weight (Semibold, Extra Bold, …)
boldModifiers = ("semi", "demi", "extra", "ultra", "super")

# bits in OS/2.fsSelection and head.macStyle
fsSelectionItalic = 1 << 0
fsSelectionBold = 1 << 5
fsSelectionRegular = 1 << 6
macStyleBold = 1 << 0
macStyleItalic = 1 << 1


def ribbiNames(typographicFamily, typographicStyle):
	"""
	Derives name IDs 1 and 2 from name IDs 16 and 17. Returns (familyName, styleName, isBold, isItalic).

	Name ID 2 is one of Regular, Italic, Bold, Bold Italic. Everything else in the typographic
	style name is moved into name ID 1, after the typographic family name:
		Family + Regular → Family, Regular
		Family + Italic → Family, Italic
		Family + Bold Italic → Family, Bold Italic
		Family + Medium Italic → Family Medium, Italic
		Family + Condensed Bold → Family Condensed, Bold
		Family + Semibold → Family Semibold, Regular
	"""
	words = typographicStyle.split()

	isItalic = any(word.lower() in italicWords for word in words)
	words = [word for word in words if word.lower() not in italicWords]

	isBold = False
	for index, word in enumerate(words):
		if word.lower() != "bold":
			continue
		if index > 0 and words[index - 1].lower() in boldModifiers:
			continue  # Semi Bold, Extra Bold, …
		isBold = True
		del words[index]
		break

	# Regular carries no information next to other words, and alone it is the default
	words = [word for word in words if word.lower() != "regular"]

	familyName = " ".join([typographicFamily] + words).strip()
	if isBold and isItalic:
		styleName = "Bold Italic"
	elif isBold:
		styleName = "Bold"
	elif isItalic:
		styleName = "Italic"
	else:
		styleName = "Regular"
	return familyName, styleName, isBold, isItalic


def namesByPlatform(nameTable):
	"""
	Returns {(platformID, platEncID, langID): {nameID: string}} for the name IDs we care about,
	so that every platform and language is handled on its own.
	"""
	relevantIDs = (familyNameID, styleNameID, fullNameID, typographicFamilyNameID, typographicStyleNameID)
	platforms = {}
	for nameRecord in nameTable.names:
		if nameRecord.nameID not in relevantIDs:
			continue
		key = (nameRecord.platformID, nameRecord.platEncID, nameRecord.langID)
		platforms.setdefault(key, {})[nameRecord.nameID] = nameRecord.toUnicode()
	return platforms


def fixStyleBits(font, isBold, isItalic):
	"""
	Sets the RIBBI bits in OS/2.fsSelection (italic, bold, regular) and head.macStyle (bold, italic)
	so they agree with the style. All other bits are kept. Returns a list of report lines for what changed.
	"""
	changes = []
	isRegular = not isBold and not isItalic

	if "OS/2" in font:
		os2Table = font["OS/2"]
		oldValue = os2Table.fsSelection
		newValue = oldValue & ~(fsSelectionItalic | fsSelectionBold | fsSelectionRegular)
		if isItalic:
			newValue |= fsSelectionItalic
		if isBold:
			newValue |= fsSelectionBold
		if isRegular:
			newValue |= fsSelectionRegular
		if newValue != oldValue:
			os2Table.fsSelection = newValue
			changes.append("OS/2 fsSelection: %s → %s" % (format(oldValue, "#018b"), format(newValue, "#018b")))

	if "head" in font:
		headTable = font["head"]
		oldValue = headTable.macStyle
		newValue = oldValue & ~(macStyleBold | macStyleItalic)
		if isBold:
			newValue |= macStyleBold
		if isItalic:
			newValue |= macStyleItalic
		if newValue != oldValue:
			headTable.macStyle = newValue
			changes.append("head macStyle: %s → %s" % (format(oldValue, "#018b"), format(newValue, "#018b")))

	return changes


def fixRIBBINames(font):
	"""
	Rewrites name IDs 1 and 2 of every platform/language, from name IDs 16 and 17 if the platform has them,
	otherwise from the full name (ID 4).
	Then sets the RIBBI style bits in OS/2 and head to match the new name ID 2 of the first platform
	handled (Windows English first). Returns (changes, warnings), both lists of report lines.
	Nothing is saved.
	"""
	changes = []
	warnings = []
	styleBitsFixed = False

	nameTable = font["name"]
	platforms = namesByPlatform(nameTable)
	# Windows names first, so the style bits are checked against the English name
	for platformKey, names in sorted(platforms.items(), key=lambda item: (item[0][0] != 3, item[0])):
		typographicFamily = names.get(typographicFamilyNameID)
		typographicStyle = names.get(typographicStyleNameID)
		if typographicFamily is None and typographicStyle is None:
			# no typographic names: the full name (ID 4) is all there is to derive IDs 1 and 2 from
			fullName = names.get(fullNameID)
			if not fullName:
				continue
			familyName, styleName, isBold, isItalic = ribbiNames("", fullName)
		elif not typographicFamily or not typographicStyle:
			warnings.append("platform %s has only one of name IDs 16 and 17, skipped." % (platformKey, ))
			continue
		else:
			familyName, styleName, isBold, isItalic = ribbiNames(typographicFamily, typographicStyle)

		for nameID, newString in ((familyNameID, familyName), (styleNameID, styleName)):
			oldString = names.get(nameID)
			if oldString != newString:
				nameTable.setName(newString, nameID, *platformKey)
				changes.append("name ID %i: ‘%s’ → ‘%s’" % (nameID, oldString if oldString is not None else "", newString))

		# the style bits exist only once per font, so they follow the first platform handled
		if not styleBitsFixed:
			changes.extend(fixStyleBits(font, isBold, isItalic))
			styleBitsFixed = True

	return changes, warnings


def addEmptyFvarAndDSIG(font):
	"""
	Adds an empty fvar table (no axes, no instances) and an empty DSIG table (no signatures)
	if the font does not have them yet. Returns a list of report lines for what was added.
	"""
	changes = []

	if "fvar" not in font:
		fvarTable = newTable("fvar")
		fvarTable.axes = []
		fvarTable.instances = []
		font["fvar"] = fvarTable
		changes.append("added empty fvar table")

	if "DSIG" not in font:
		dsigTable = newTable("DSIG")
		dsigTable.ulVersion = 1
		dsigTable.usFlag = 0
		dsigTable.usNumSigs = 0
		dsigTable.signatureRecords = []
		font["DSIG"] = dsigTable
		changes.append("added empty DSIG table")

	return changes


def postProcessFont(fontPath):
	"""
	Opens an exported font, fixes name IDs 1 and 2 and the style bits, adds an empty fvar and DSIG to TTFs,
	saves it if anything changed, and reports in the Macro Window.
	"""
	fileName = os.path.basename(fontPath)
	font = ttLib.TTFont(fontPath)
	if "name" not in font:
		print("⚠️ Better Static Export: no name table in %s, skipped." % fileName)
		return

	changes, warnings = fixRIBBINames(font)
	if fontPath.lower().endswith(".ttf"):
		changes.extend(addEmptyFvarAndDSIG(font))
	if changes:
		font.save(fontPath, reorderTables=False)
		print("✅ Better Static Export: fixed %s" % fileName)
		for change in changes:
			print("\t↔️ %s" % change)
	else:
		print("☑️ Better Static Export: nothing to fix in %s" % fileName)
	for warning in warnings:
		print("\t⚠️ %s" % warning)
	font.close()


class BetterStaticExport(GeneralPlugin):

	@objc.python_method
	def settings(self):
		self.name = Glyphs.localize({
			'en': 'Better Static Export',
			'de': 'Besserer statischer Export',
			'fr': 'Meilleure exportation statique',
			'es': 'Mejor exportación estática',
			'pt': 'Melhor exportação estática',
		})

	@objc.python_method
	def start(self):
		# callback
		Glyphs.addCallback(self.fontsExported_, DOCUMENTEXPORTED)

		# menu item
		newMenuItem = NSMenuItem.new()
		newMenuItem.setTitle_(self.name)

		try:
			image = NSImage.imageWithSystemSymbolName_accessibilityDescription_("checkmark", "checkmark")
			newMenuItem.setImage_(image)
		except Exception:
			newMenuItem.setState_(True)
		Glyphs.menu[FILE_MENU].append(newMenuItem)

	def fontsExported_(self, info):
		exportInfo = info.object()
		instance = exportInfo["instance"]
		if instance.type != INSTANCETYPESINGLE:
			return False, None

		for fontPath in exportInfo["fontFilePaths"]:
			if not fontPath.lower().endswith(fontExtensions):
				continue
			try:
				postProcessFont(fontPath)
			except Exception:
				# report which file it was, then keep going with the other files
				import traceback
				print("❌ Better Static Export: could not process %s" % os.path.basename(fontPath))
				print(traceback.format_exc())
				Glyphs.showMacroWindow()

		return True, "Static fonts post-processed."

	@objc.python_method
	def __del__(self):
		Glyphs.removeCallback(self.fontsExported_, DOCUMENTEXPORTED)

	@objc.python_method
	def __file__(self):
		"""Please leave this method unchanged"""
		return __file__
