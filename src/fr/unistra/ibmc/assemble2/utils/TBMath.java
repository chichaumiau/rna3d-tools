package fr.unistra.ibmc.assemble2.utils;

import java.text.DecimalFormat;

public class TBMath {

    public static final double DegreeToRadian = Math.PI / 180;

    public static String doubleFormat(double value, int total, int afterDot) {
        String ret = "";
        String pattern = "0.";
        for (int i = 0; i < afterDot; i++)
            pattern += "0";
        for (int i = 0; i < total - (afterDot + 2); i++)
            pattern = "#" + pattern;
        DecimalFormat form = new DecimalFormat(pattern);
        ret = form.format(value).replace(',', '.');
        while (ret.length() < total)
            ret = " " + ret;

        if (ret.length() > total) {
            System.out.println("inapropriate string length while formatting the text " + value + " in format " + total + "F" + afterDot);
            System.out.println("pattern "+pattern);
            System.out.println("result "+ret);
            if (ret.length() > total)
                ret = ret.substring(0, total);
            System.out.println("after fix: "+ret);
        }

        return ret;
    }

    public static String intFormat(int value, int total) throws Exception {
        String ret = "" + value;
        while (ret.length() < total) {
            ret = " " + ret;
        }
            if (ret.length() > total) {
                throw new Exception("inapropriate string length while formatting the text " + value + "in format I" + total);
            }

        return ret;
    }

    public static boolean isNumber(String s) {
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            if ((c != '0') && (c != '1') && (c != '2') && (c != '3') && (c != '4') && (c != '5') && (c != '6') && (c != '7') && (c != '8') && (c != '9') && (c != '-') && (c != '.')) {
                return false;
            }

        }
        return true;
    }

    public static int endOfInt(String s) {
        int ret = -1;

        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            if ((c == '0') || (c == '1') || (c == '2') || (c == '3') || (c == '4') || (c == '5') || (c == '6') || (c == '7') || (c == '8') || (c == '9')) {
                ret++;
            } else {
                break;
            }
        }

        return ret;
    }
}
